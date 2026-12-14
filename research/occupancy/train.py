"""Huấn luyện lần lượt gradient boosting, GRU và GRU gộp theo AHU."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import time

import numpy as np
from scipy.special import logsumexp, softmax
from threadpoolctl import threadpool_limits

from .base_policy import ROOT
from .benchmark_p0 import write_atomic, write_json
from .evaluate import (CLIMATES, empty_persistence, evaluate, fit_temperature,
                       occupancy_posterior, report_scores)
from .features import FEATURES, P3, episodes, prepare

MODEL_NAMES = {"boost": "Gradient boosting", "gru": "GRU 32", "ahu_gru": "GRU 32 + thông tin AHU"}
REPORT = ROOT / "reports/occupancy/p3.md"
SEED = 49003


@dataclass
class Episode:
    path: Path
    climate: str
    labels: np.ndarray
    total: np.ndarray
    minute: np.ndarray
    groups: np.ndarray

    @property
    def rooms(self):
        return self.labels.shape[1]

    def x(self):
        with np.load(self.path, allow_pickle=False) as data:
            return data["x"]

    def windows(self):
        mask = (360 <= self.minute) & (self.minute <= 1145)
        changes = np.flatnonzero(np.diff(mask, prepend=False, append=False))
        return [slice(first, last) for first, last in zip(changes[::2], changes[1::2], strict=True)
                if np.any(self.total[first:last] > 0)]


def load_episode(row):
    path = prepare(row)
    with np.load(path, allow_pickle=False) as data:
        return Episode(path, row["climate"], data["labels"], data["total"], data["minute"], data["ahu"])


def event_features(episode):
    x = episode.x()
    change = np.diff(episode.total, prepend=0)
    times = np.flatnonzero(change)
    history = x[np.maximum(times[:, None] - np.arange(12), 0)]
    residual_channels = np.array((1, 2, 3, 4))
    recent = history[:, [0, 1, 2, 3, 5, 11]][..., residual_channels]
    recent = recent.transpose(0, 2, 1, 3).reshape(len(times), episode.rooms, 24)
    offset = history[..., residual_channels]
    direction = np.sign(change[times]).astype(np.float32)[:, None, None]
    rank = np.argsort(np.argsort(direction * offset[:, 0], axis=1), axis=1) / max(episode.rooms - 1, 1)
    extra = np.repeat(np.column_stack((change[times], episode.total[times - 1] / episode.rooms))[:, None],
                      episode.rooms, axis=1)
    inputs = np.concatenate((x[times], recent, offset.mean(1), offset.std(1), rank, extra), axis=-1)
    labels = episode.labels.astype(np.int8)
    targets = np.abs(labels[np.maximum(times - 1, 0)] - labels[np.maximum(times - 2, 0)])
    if np.any(times < 2) or not np.array_equal(targets.sum(axis=1), np.abs(change[times])):
        raise ValueError(f"Biến cố người không khớp nhãn: {episode.path.name}.")
    return times, inputs.astype(np.float32), targets


def train_boost(train, selection, threads, output_dir):
    from joblib import dump
    from sklearn.ensemble import HistGradientBoostingClassifier

    rng = np.random.default_rng(SEED)
    inputs, targets, weights = [], [], []
    for ep in train:
        _, x, y = event_features(ep)
        keep = (y > 0) | (rng.random(y.shape) < .35)
        inputs.append(x[keep])
        targets.append(y[keep])
        # Trọng số khôi phục tần suất tự nhiên của các phòng không thay đổi.
        weights.append(np.where(y[keep] == 0, 1. / .35, 1.))
    x_train, y_train, w_train = (np.concatenate(values) for values in (inputs, targets, weights))
    del inputs, targets, weights
    model = HistGradientBoostingClassifier(max_iter=110, learning_rate=.075, max_leaf_nodes=24,
                                           l2_regularization=2., early_stopping=False, random_state=SEED)
    with threadpool_limits(threads):
        model.fit(x_train, y_train, sample_weight=w_train)
        del x_train, y_train, w_train
        if not np.array_equal(model.classes_, np.arange(3)):
            raise ValueError("Thiếu lớp biến cố người khi huấn luyện gradient boosting.")
        full_logits, calibration, targets = [], [], []
        for ep in selection:
            times, x, y = event_features(ep)
            logp = np.log(np.maximum(model.predict_proba(x.reshape(-1, x.shape[-1])), 1.e-12))
            logits = np.zeros((*ep.labels.shape, 3), dtype=np.float32)
            logits[times] = logp.reshape(len(times), ep.rooms, 3)
            full_logits.append(logits)
            calibration.append(logp)
            targets.append(y.reshape(-1))
    scale = fit_temperature(np.concatenate(calibration), np.concatenate(targets))
    dump(dict(model=model, temperature=scale, columns=FEATURES), output_dir / "gradient-boosting.joblib")
    return full_logits, scale, []


def normalization(train):
    total = squared = np.zeros(len(FEATURES), dtype=np.float64)
    count = 0
    for ep in train:
        x = ep.x()[::6].reshape(-1, len(FEATURES))
        total = total + x.sum(axis=0, dtype=np.float64)
        squared = squared + np.square(x, dtype=np.float64).sum(axis=0)
        count += len(x)
    mean = total / count
    std = np.sqrt(np.maximum(squared / count - mean * mean, 1.e-8))
    return mean.astype(np.float32), std.astype(np.float32)


def build_gru(use_ahu):
    import torch
    from torch import nn

    class GRU(nn.Module):
        def __init__(self):
            super().__init__()
            self.context = nn.Linear(len(FEATURES), 16) if use_ahu else None
            self.recurrent = nn.GRU(len(FEATURES) + 16 * use_ahu, 32, batch_first=True)
            self.head = nn.Linear(32, 3)

        def forward(self, x, groups):
            days, rooms, length, _ = x.shape
            if self.context is not None:
                encoded = torch.tanh(self.context(x))
                summary = torch.einsum("ij,djth->dith", groups, encoded)
                x = torch.cat((x, summary), dim=-1)
            hidden, _ = self.recurrent(x.reshape(days * rooms, length, -1))
            return self.head(hidden).reshape(days, rooms, length, 3)

    return GRU()


def window_groups(ep, x):
    import torch

    by_length = {}
    for window in ep.windows():
        by_length.setdefault(window.stop - window.start, []).append(window)
    for windows in by_length.values():
        sequence = np.stack([x[window].transpose(1, 0, 2) for window in windows])
        yield windows, torch.from_numpy(sequence)


def groups(ep):
    import torch

    same = (ep.groups[:, None] == ep.groups).astype(np.float32)
    return torch.from_numpy(same / same.sum(1, keepdims=True))


def gru_infer(model, ep, mean, std):
    import torch

    normalized = np.clip((ep.x() - mean) / std, -12., 12.)
    logits = np.zeros((*ep.labels.shape, 3), dtype=np.float32)
    peers = groups(ep)
    with torch.inference_mode():
        for windows, batches in window_groups(ep, normalized):
            output = model(batches, peers).numpy()
            for window, sample in zip(windows, output, strict=True):
                logits[window] = sample.transpose(1, 0, 2)
    return logits


def train_gru(train, selection, threads, epochs, use_ahu, output_dir):
    import torch
    from torch import nn

    def target(ep):
        return np.vstack((np.zeros_like(ep.labels[:1]), ep.labels[:-1]))

    def calibration_rows(logits, ep):
        active = np.flatnonzero((ep.total > 0) & (ep.minute >= 360) & (ep.minute <= 1145))[::3]
        return logits[active].reshape(-1, 3), target(ep)[active].reshape(-1)

    torch.set_num_threads(threads)
    torch.manual_seed(SEED + int(use_ahu))
    rng = np.random.default_rng(SEED)
    mean, std = normalization(train)
    model = build_gru(use_ahu)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.002, weight_decay=1.e-4)
    criterion = nn.CrossEntropyLoss()
    best_state, best_loss, stale = None, float("inf"), 0
    history = []
    for epoch in range(epochs):
        model.train()
        started = time.monotonic()
        for index in rng.permutation(len(train)):
            ep = train[index]
            labels = target(ep)
            normalized = np.clip((ep.x() - mean) / std, -12., 12.)
            peers = groups(ep)
            for windows, batches in window_groups(ep, normalized):
                y = torch.from_numpy(np.stack([labels[window].T for window in windows]).astype(np.int64))
                optimizer.zero_grad(set_to_none=True)
                output = model(batches, peers)
                loss = criterion(output.reshape(-1, 3), y.reshape(-1))
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 1.)
                optimizer.step()
        model.eval()
        loss_sum, count = 0., 0
        for ep in selection:
            logits, y = calibration_rows(gru_infer(model, ep, mean, std), ep)
            loss_sum += float((logsumexp(logits, axis=1) - logits[np.arange(len(y)), y]).sum(dtype=np.float64))
            count += len(y)
        validation_loss = loss_sum / count
        history.append(dict(epoch=epoch + 1, nll=validation_loss, seconds=time.monotonic() - started))
        print(f"GRU{' + AHU' if use_ahu else ''}, epoch {epoch + 1}: NLL chọn mô hình {validation_loss:.6f}, "
              f"{history[-1]['seconds']:.1f} giây.", flush=True)
        if validation_loss < best_loss - 1.e-4:
            best_loss, stale = validation_loss, 0
            best_state = {name: value.detach().clone() for name, value in model.state_dict().items()}
        else:
            stale += 1
        if stale >= 2:
            break
    model.load_state_dict(best_state)
    model.eval()
    full = [gru_infer(model, ep, mean, std) for ep in selection]
    logits, labels = zip(*(calibration_rows(values, ep) for values, ep in zip(full, selection, strict=True)))
    scale = fit_temperature(np.concatenate(logits), np.concatenate(labels))
    torch.save(dict(state_dict=best_state, temperature=scale, mean=torch.from_numpy(mean), std=torch.from_numpy(std),
                    feature_names=FEATURES, use_ahu=use_ahu), output_dir / ("ahu-gru.pt" if use_ahu else "gru.pt"))
    return full, scale, history


def format_percent(value):
    return "—" if value is None else f"{value:.2%}"


def format_score(value):
    return "—" if value is None else f"{value:+.6f}"


def table(rows):
    lines = ["| Khí hậu | Bước | Phát hiện đúng | Nhầm | Độ phủ | Tỉ lệ nhầm | Lợi ích ròng / 1.000 bước |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for climate, row in rows.items():
        lines.append(f"| {'Toàn bộ' if climate == 'all' else climate.title()} | {row['steps']:,} | "
                     f"{row['detected']:,} | {row['wrong']:,} | {format_percent(row['coverage'])} | "
                     f"{format_percent(row['false_rate'])} | {format_score(row['net_per_1000'])} |")
    return "\n".join(lines)


def write_report(results, baseline, report_path, expanded):
    heading = "# P3 — Chấm lại sau một lần tăng dữ liệu" if expanded else "# P3 — Nhận biết phòng trống"
    dataset = ("160 lượt huấn luyện, bổ sung 80 lượt từ kế hoạch P2 ban đầu. "
               "Giữ đúng 20 lượt chọn mô hình, đã đối chiếu seed, đường dẫn và SHA-256 từng tệp. " if expanded else
               "80 lượt huấn luyện và 20 lượt chọn mô hình trên các tòa khác. ")
    lines = [heading, "", "## Luật Round 2", "",
             "Luật và mục Data của Kaggle cho phép tạo dữ liệu huấn luyện từ simulator công khai. "
             "Trong thread về seed, đồng tổ chức Ayush Rai cấm phát lại mô hình người theo seed và yêu cầu policy "
             "chỉ dựa trên điều nó quan sát được. Thread hỏi riêng về suy luận theo phòng và thread cập nhật Round 2 "
             "chưa có câu trả lời trực tiếp cho phương pháp này. P3 chạy cục bộ theo cách hiểu rằng suy luận nhân quả "
             "từ quan sát hợp lệ và metadata công khai phù hợp với giới hạn đó. Cần kiểm tra lại thread trước P6. "
             "[Luật](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/rules) · "
             "[Dữ liệu](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/data) · "
             "[Phản hồi về seed](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/752678) · "
             "[Câu hỏi theo phòng](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/760659) · "
             "[Cập nhật Round 2](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/761628)", "",
             "## Thiết kế", "",
             f"{dataset}Nhóm chọn mô hình có bốn lượt mỗi khí hậu. "
             "Tách trạng thái theo từng lượt. Nhãn P2 chỉ dùng làm mục tiêu và để chấm. Các đặc trưng dùng bộ quan sát công khai, "
             "lịch sử sáu bước của lưu lượng và nhiệt sưởi ước lượng từ cảm biến, cùng phần dư ARX và phần dư so với nhóm AHU. "
             "Cửa sổ phát hiện biến cố có 12 quan sát kết thúc ở bước hiện tại. Đầu ra điều chỉnh tổng kỳ vọng đúng bằng tổng "
             "người quan sát và chỉ đổi theo chiều của lịch đến/về. Đánh giá trên nhóm chọn mô hình cũng dùng để hiệu chỉnh "
             "xác suất và chọn ngưỡng, do đó kết quả là kiểm định phát triển trên tòa chưa học.", "",
             "Các bảng dùng khung 13–19h khi tổng người quan sát còn dương. Tỉ lệ nhầm là số phòng còn người trong số phòng "
             "được chọn để nới. Dấu — nghĩa là mẫu số bằng 0. Lợi ích ròng dùng nhãn hiện tại để ước tính điểm trên 1.000 bước "
             "đủ điều kiện. Dùng d = 1,5 K, quy đổi tuyến tính mức tiết kiệm từ 4 K và chia theo số phòng. "
             "Phạt một phòng vẫn có người theo số người thực trong phòng. Đây là ước tính P4.1, cần phép chấm simulator "
             "theo cặp để biết điểm controller.", "",
             "## Kết quả", "",
             "| Mô hình | Độ phủ | Tỉ lệ nhầm | Khí hậu có lợi ích dương | Qua P3 |",
             "| --- | ---: | ---: | ---: | --- |"]
    for name, row in [("Chỉ dùng tổng người", baseline),
                      *((MODEL_NAMES[model], result["selected"]) for model, result in results.items())]:
        overall = row["all"]["all"]
        lines.append(f"| {name} | {format_percent(overall['coverage'])} | {format_percent(overall['false_rate'])} | "
                     f"{len(row['positive'])}/5 | {'Có' if row['passed'] else 'Không'} |")
    for model, result in results.items():
        selected = result["selected"]
        lines.extend(["", f"### {MODEL_NAMES[model]}", "",
                      f"Nhiệt độ hiệu chỉnh {result['temperature']:.3f}. Ngưỡng xác suất bổ sung "
                      f"{selected['cutoff']:.3f}. Khí hậu đạt đủ ba tiêu chí riêng "
                      f"{', '.join(selected['passed_climates']) or 'không có'}.", "", table(selected["all"])])
        if model == next(reversed(results)):
            lines.extend(["", "#### 24 giờ đầu", "", table(selected["first_day"]), "",
                          "#### Buổi chiều đầu tiên có người", "", table(selected["first_work_afternoon"])])
    if results:
        selected = results[next(reversed(results))]["selected"]
        suitable = set(selected["passed_climates"]) & {"atlanta", "denver"}
        if selected["passed"]:
            decision = "Đạt tiêu chí chung để sang P4."
        elif expanded and len(results) == len(MODEL_NAMES):
            decision = "Cả ba mức vẫn chưa đạt sau lần tăng dữ liệu. Dừng P3, giữ bản P0 ColdTankPolicy."
        elif expanded:
            decision = "Mức đã chạy chưa đạt. Đang tiếp tục mức kế tiếp trong P3."
        elif suitable:
            decision = f"Đạt riêng ở {', '.join(sorted(suitable))}. Chỉ vùng này đủ căn cứ để thử P4."
        else:
            decision = "Chưa đạt tiêu chí sang P4 trên 100 lượt P2."
        lines.extend(["", "## Quyết định", "", decision])
    write_atomic(report_path, "\n".join(lines) + "\n")


def threshold_frontier(scores, labels):
    from sklearn.metrics import roc_auc_score

    rank = np.argsort(-scores, kind="stable")
    sorted_scores, empty = scores[rank], labels[rank]
    hits = np.cumsum(empty)
    total = np.arange(1, len(labels) + 1)
    distinct = np.r_[sorted_scores[1:] != sorted_scores[:-1], True]
    good = np.flatnonzero(distinct & ((total - hits) / total <= .01))
    row = dict(auc=float(roc_auc_score(labels, scores)), max_probability=float(sorted_scores[0]),
               coverage_at_one_percent=0., false_rate=None, threshold=None)
    if good.size:
        index = good[-1]
        row.update(coverage_at_one_percent=float(hits[index] / hits[-1]),
                   false_rate=float((total[index] - hits[index]) / total[index]),
                   threshold=float(sorted_scores[index]))
    return row


def diagnostics(selection, threads, output_dir, report_path, expanded):
    from joblib import load

    output = json.loads((output_dir / "model-search.json").read_text(encoding="utf-8"))
    support = [(ep.minute >= 780) & (ep.minute < 1140) & (ep.total > 0) for ep in selection]
    empty = np.concatenate([(ep.labels[mask] == 0).reshape(-1) for ep, mask in zip(selection, support, strict=True)])
    result = {}
    for kind, row in output["models"].items():
        temperature = row["temperature"]
        if kind == "boost":
            checkpoint = load(output_dir / "gradient-boosting.joblib")
            full = []
            with threadpool_limits(threads):
                for ep in selection:
                    times, x, _ = event_features(ep)
                    logp = np.log(np.maximum(checkpoint["model"].predict_proba(x.reshape(-1, x.shape[-1])), 1.e-12))
                    logits = np.zeros((*ep.labels.shape, 3), dtype=np.float32)
                    logits[times] = logp.reshape(len(times), ep.rooms, 3)
                    full.append(logits)
        else:
            import torch

            torch.set_num_threads(threads)
            checkpoint = torch.load(output_dir / ("ahu-gru.pt" if kind == "ahu_gru" else "gru.pt"),
                                    map_location="cpu", weights_only=True)
            model = build_gru(checkpoint["use_ahu"])
            model.load_state_dict(checkpoint["state_dict"])
            model.eval()
            full = [gru_infer(model, ep, checkpoint["mean"].numpy(), checkpoint["std"].numpy()) for ep in selection]
        posterior = [(ep, occupancy_posterior(raw, ep.total, ep.minute, temperature, kind))
                     for ep, raw in zip(selection, full, strict=True)]
        replay = report_scores(posterior, row["selected"]["cutoff"])
        if replay != row["selected"]:
            raise ValueError(f"Checkpoint {kind} không tái lập đúng bảng P3.")
        p = np.concatenate([scores[mask].reshape(-1) for (_, scores), mask in zip(posterior, support, strict=True)])
        result[kind] = {"constrained": threshold_frontier(p, empty)}
        if kind != "boost":
            p_raw = np.concatenate([softmax(logits[mask] / temperature, axis=-1)[..., 0].reshape(-1)
                                    for logits, mask in zip(full, support, strict=True)])
            result[kind]["raw"] = threshold_frontier(p_raw, empty)
    write_json(output_dir / "diagnostics.json", result)
    write_report(output["models"], output["baseline"], report_path, expanded)
    lines = ["", "## Khả năng phát hiện khi bỏ điều kiện lợi ích", "",
             "Quét toàn bộ ngưỡng xác suất để đo mức độ phủ tối đa với tỉ lệ nhầm ≤1%. "
             "Chọn ngưỡng trực tiếp trên tập chọn mô hình nên đây là phép kiểm lạc quan trên cùng dữ liệu, "
             "dùng để kiểm tra ảnh hưởng của điều kiện lợi ích. Đã nạp lại checkpoint và tái lập các bảng chính.", "",
             "| Mô hình | Đầu ra | ROC-AUC | Độ phủ tối đa ở ≤1% nhầm |",
             "| --- | --- | ---: | ---: |"]
    for kind, variants in result.items():
        for variant, scores in variants.items():
            lines.append(f"| {MODEL_NAMES[kind]} | {'Khớp tổng người' if variant == 'constrained' else 'GRU trực tiếp'} | "
                         f"{scores['auc']:.3f} | {format_percent(scores['coverage_at_one_percent'])} |")
    write_atomic(report_path, report_path.read_text(encoding="utf-8") + "\n".join(lines) + "\n")
    print(json.dumps(result, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threads", type=int, default=3)
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--only", choices=tuple(MODEL_NAMES))
    parser.add_argument("--diagnostics", action="store_true")
    parser.add_argument("--expanded", action="store_true", help="Dùng 160 lượt học và 20 lượt chấm đã khóa.")
    args = parser.parse_args()
    if args.threads < 1 or args.epochs < 1:
        parser.error("Số luồng và epoch phải dương.")
    output_dir, report_path = P3, REPORT
    if args.expanded:
        from .expand_p3 import EXPANDED, expanded_episodes

        output_dir, report_path = EXPANDED, REPORT.with_name("p3_expanded.md")
        train_rows, selection_rows = expanded_episodes()
    else:
        train_rows, selection_rows = episodes()
    output_dir.mkdir(parents=True, exist_ok=True)
    selection = [load_episode(row) for row in selection_rows]
    if args.diagnostics:
        diagnostics(selection, args.threads, output_dir, report_path, args.expanded)
        return
    train = [load_episode(row) for row in train_rows]
    baseline = report_scores([(ep, empty_persistence(ep.total, ep.rooms)) for ep in selection], 0.)
    destination = output_dir / "model-search.json"
    results = json.loads(destination.read_text(encoding="utf-8"))["models"] if args.only and destination.exists() else {}
    scope = (args.only,) if args.only else MODEL_NAMES
    for kind in scope:
        print(f"Bắt đầu {MODEL_NAMES[kind]}.", flush=True)
        started = time.monotonic()
        if kind == "boost":
            logits, scale, history = train_boost(train, selection, args.threads, output_dir)
        else:
            logits, scale, history = train_gru(train, selection, args.threads, args.epochs,
                                              kind == "ahu_gru", output_dir)
        evidence = [(ep, occupancy_posterior(raw, ep.total, ep.minute, scale, kind))
                    for ep, raw in zip(selection, logits, strict=True)]
        selected, sweep = evaluate(evidence)
        results[kind] = dict(temperature=scale, seconds=time.monotonic() - started,
                             selected=selected, threshold_sweep=sweep, history=history)
        write_json(destination, dict(baseline=baseline, models=results,
                                     train_seeds=[row["seed"] for row in train_rows],
                                     selection_seeds=[row["seed"] for row in selection_rows]))
        write_report(results, baseline, report_path, args.expanded)
        print(f"{MODEL_NAMES[kind]}: {'đạt' if selected['passed'] else 'chưa đạt'}; "
              f"{len(selected['positive'])}/5 khí hậu có lợi ích ròng dương.", flush=True)
        if selected["passed"]:
            break


if __name__ == "__main__":
    main()
