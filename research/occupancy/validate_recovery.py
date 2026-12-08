"""Chấm 30 ngày trên tập phát triển và khóa ứng viên trước khi mở D5."""

import argparse
from pathlib import Path

import numpy as np
import yaml

from research.iteration2.prepare_iteration2_scenarios import DATA, SPLIT

from .base_policy import ROOT
from .benchmark_p0 import write_atomic, write_json
from .benchmark_recovery import ARMS, RUN, Episode, pairs_for, read_json, recovery_episodes, run_batch, source_hashes
from .expand_p3 import sha256


HORIZON = 8640
SEED = 71004
DEV_EXTRA = ("building_0610/phoenix_7", "building_0611/phoenix_7", "building_0630/fairbanks_6",
             "building_0631/fairbanks_6", "building_0610/denver_1", "building_0630/singapore_2")
LOCK = RUN / "p5_2_lock.json"
SCENARIOS = DATA / "scenarios"


def check_sha(path):
    value = sha256(path)
    if path.with_suffix(".sha256").read_text(encoding="ascii").split()[0] != value:
        raise ValueError(f"SHA-256 không khớp: {path.name}.")
    return value


def candidate():
    result = read_json(RUN / "p4_6.json")
    if result["hashes"] != source_hashes():
        raise ValueError("Mã hoặc mô hình đã đổi từ lượt P4.6.")
    return result["selected"], result["hashes"]


def assert_artifacts(case, artifacts):
    if set(artifacts) != {"config.gin", "floor_plan.npy", "zone_map.npy"}:
        raise ValueError(f"Thiếu nguồn kịch bản {case}.")
    for name, expected in artifacts.items():
        if sha256(SCENARIOS / case / name) != expected:
            raise ValueError(f"Tệp kịch bản đã đổi: {case}/{name}.")


def episodes_for(suite, cases):
    return [Episode(suite, case, SEED, HORIZON, str(SCENARIOS / case / "config.gin")) for case in cases]


def development_cases():
    checksum = check_sha(SPLIT)
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))["splits"]
    chosen = {name: [case for case in DEV_EXTRA if case in split[name]["pairs"]] for name in ("D3", "D4")}
    groups = {"D2": split["D2"]["pairs"], **chosen}
    combined = [case for cases in groups.values() for case in cases]
    if len(groups["D2"]) != 8 or len(combined) != 14 or len(set(combined)) != 14:
        raise ValueError("Cần đủ tám cặp D2 và sáu cặp phát triển đã chọn trước.")
    for group, cases in groups.items():
        receipt = read_json(DATA / f"scenario_receipt_{group.lower()}_pairs.json")
        if receipt["split_sha256"] != checksum or receipt["group"] != group:
            raise ValueError(f"Receipt không khớp nhóm {group}.")
        for case in cases:
            assert_artifacts(case, receipt["scenarios"][case])
    return episodes_for("dev", combined)


def lock_candidate(arm, hashes):
    dev_path = RUN / "p5_1.json"
    development = read_json(dev_path)
    if not development["passed"] or development["arm"] != arm or development["hashes"] != hashes:
        raise ValueError("Chỉ mở D5 khi đúng ứng viên đã qua P5.1.")
    if development["worse_errors"]:
        raise ValueError("Cần xử lý mức tăng tỉ lệ nhầm trên tòa lạ trước khi khóa D5.")
    lock = dict(arm=arm, cutoff_minute=ARMS[arm][0], early_minutes=ARMS[arm][1], setback_k=1.5, seed=SEED,
                steps=HORIZON, hashes=hashes, validation_source=sha256(Path(__file__)),
                development=sha256(dev_path))
    if LOCK.exists():
        check_sha(LOCK)
        if read_json(LOCK) != lock:
            raise ValueError("Ứng viên D5 đã khóa. Không đổi cấu hình để chấm lại.")
    else:
        write_json(LOCK, lock)
        write_atomic(LOCK.with_suffix(".sha256"), f"{sha256(LOCK)}  {LOCK.name}\n")


def final_cases():
    path = ROOT / "configs/research_iteration_2/d5-final.yaml"
    check_sha(path)
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    cases = manifest["pairs"]
    if manifest["group"] != "D5" or len(cases) != 30 or len(set(cases)) != 30 or manifest["steps_per_pair"] != HORIZON:
        raise ValueError("D5 phải có đúng 30 cặp 8.640 bước.")
    for name, expected in manifest["weather_source_sha256"].items():
        if sha256(ROOT / name) != expected:
            raise ValueError("Nguồn thời tiết D5 đã đổi.")
    for case in cases:
        assert_artifacts(case, manifest["scenario_artifacts"][case])
    return episodes_for("d5", cases)


def false_rate(rows):
    wrong = sum(row["wrong"] for row in rows)
    chosen = wrong + sum(row["detected"] for row in rows)
    return wrong / chosen if chosen else None


def summarize(episodes, arm, hashes, stage):
    rows = [dict(climate=episode.climate, case=episode.case, base=base["score"], candidate=result["score"],
                 change=result["score"] / base["score"] - 1, wrong=result["wrong"],
                 detected=result["detected"], empty=result["empty"],
                 disabled_reason=result["disabled_reason"])
            for episode, base, result in pairs_for(episodes, "base", arm)]
    climates = sorted({row["climate"] for row in rows})
    def score_change(group):
        return float(np.mean([row["candidate"] for row in group]) / np.mean([row["base"] for row in group]) - 1)

    changes = {climate: score_change([row for row in rows if row["climate"] == climate]) for climate in climates}
    mean = score_change(rows)
    failed_climates = [climate for climate in climates if changes[climate] > 0]
    worst = max(row["change"] for row in rows)
    passed = mean < 0 and not failed_climates and (stage != "p5_2" or worst <= .01)
    previous = [read_json(episode.path(arm)) for episode in recovery_episodes() if episode.suite == "p45"]
    old_error, new_error = false_rate(previous), false_rate(rows)
    # Mốc 0,5% trong kế hoạch là cờ xem lại dữ liệu. Đối chiếu thêm với
    # tỉ lệ của chính controller trong P4.6 để bắt mức tăng có ý nghĩa.
    worse_errors = old_error is not None and new_error is not None and new_error > .005 and new_error - old_error >= .004
    result = dict(arm=arm, hashes=hashes, passed=passed, mean=mean, changes=changes, worst=worst,
                  failed_climates=failed_climates, p46_false=old_error, false_rate=new_error,
                  worse_errors=worse_errors, rows=rows)
    write_json(RUN / f"{stage}.json", result)
    report(stage, result)
    print(f"{stage}: đổi điểm trung bình {mean:+.3%}. {'Đạt' if passed else 'Chưa đạt'}.", flush=True)


def percent(rate):
    return "—" if rate is None else f"{rate:+.3%}".replace(".", ",")


def report(stage, result):
    rows = result["rows"]
    lines = [f"# {'P5.2 — D5' if stage == 'p5_2' else 'P5.1 — Tập phát triển'}", "",
             f"Đối chiếu {len(rows)} cặp 30 ngày với cùng kịch bản và seed người {SEED}. "
             f"Lịch nới đã chọn là {result['arm']}, độ nới 1,5 K. Điểm thấp hơn là tốt hơn.", "",
             "| Khí hậu | Số cặp | Đổi điểm trung bình |",
             "| --- | ---: | ---: |"]
    for climate, change in result["changes"].items():
        lines.append(f"| {climate.capitalize()} | {sum(row['climate'] == climate for row in rows)} | {percent(change)} |")
    lines.extend(["", f"Toàn bộ {percent(result['mean'])}. Cặp xấu nhất {percent(result['worst'])}. "
                  f"Tỉ lệ nhầm {percent(result['false_rate'])}, so với {percent(result['p46_false'])} "
                  "trên 10 cặp P4.6 dùng cùng cách chọn phòng. Mức đổi điểm lấy từ trung bình điểm "
                  "từng kịch bản rồi so hai trung bình.", "",
                  "Đạt điều kiện." if result["passed"] else "Chưa đạt điều kiện.", ""])
    if stage == "p5_1" and result["worse_errors"]:
        lines.extend(["Tỉ lệ nhầm trên tòa lạ tăng đủ để xem lại mô hình trước khi khóa D5.", ""])
    write_atomic(ROOT / "reports/occupancy" / f"{stage}.md", "\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("dev", "final"), required=True)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    arm, hashes = candidate()
    if args.stage == "dev":
        episodes = development_cases()
        stage = "p5_1"
    else:
        if (RUN / "p5_2-kaggle").exists():
            print("P5.2 được chuyển sang notebook Kaggle riêng tư. Bỏ qua lượt local.", flush=True)
            return
        lock_candidate(arm, hashes)
        if (RUN / "p5_2.json").exists():
            print("D5 đã có kết quả, giữ lần chấm đã khóa.", flush=True)
            return
        episodes = final_cases()
        stage = "p5_2"
    current = run_batch(episodes, ("base", arm), args.workers)
    if current != hashes or current != source_hashes():
        raise ValueError("Mã hoặc mô hình đã đổi trong lần chấm.")
    summarize(episodes, arm, hashes, stage)


if __name__ == "__main__":
    main()
