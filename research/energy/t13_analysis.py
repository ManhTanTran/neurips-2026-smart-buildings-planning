"""Bước 4 T13, chỉ đọc dữ liệu đã tải, không nhập simulator."""
from collections import Counter
import csv
from hashlib import sha256
import json
from math import fsum, isclose, isfinite
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "experiments/energy/t13-kaggle"
K1 = DATA / "api-604cf0b5/output-v1"
T9 = ROOT.parents[1] / "t9" / ROOT.name / "experiments/energy/t9-kaggle/api-a6e136da/output-v2/t9_nights.csv"
BRANCHES = tuple(f"N{i}" for i in range(6))
STARTS = (156, 444, 732, 1020, 1308, 2172)
FB = "building_train_5/fairbanks_5"
FIELDS = ("score", "comfort", "energy", "carbon", "fan_kwh", "cooling_kwh", "gas_kwh")
WINDOWS = (288, 132, 420)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def forecast_metrics(a):
    pred, truth = a["forecast_kwh"], a["truth_n0_kwh"]
    err = pred - truth
    return dict(n=len(a), forecast_kwh=float(pred.sum()), actual_kwh=float(truth.sum()),
                mae_kwh=float(np.abs(err).mean()), rmse_kwh=float(np.sqrt(np.mean(err**2))),
                bias_kwh=float(err.mean()), wape_pct=float(100*np.abs(err).sum()/truth.sum()),
                pearson=float(np.corrcoef(pred, truth)[0, 1]) if pred.std() and truth.std() else None,
                tp=int(((pred > 0) & (truth > 0)).sum()), fp=int(((pred > 0) & (truth == 0)).sum()),
                fn=int(((pred == 0) & (truth > 0)).sum()), tn=int(((pred == 0) & (truth == 0)).sum()))


def main():
    result = json.loads((K1/"t13_k1_result.json").read_bytes())
    closed = result["closed_loop"]
    cases = sorted(closed)
    skipped = sorted(result["t9"]["zero_delta_cases"])
    require((result["status"], result["seed"], len(cases), result["rows"]) ==
            ("hoàn tất", 72001, 8, 288), "Phiên K1 không đầy đủ")
    bundle = DATA/"t13_k1_input.zip"
    require(digest(bundle) == "604cf0b588953d80af5bb0440e09702c1bc2dce2214962e1e93630ca1a2bc7a0", "Sai gói K1")
    with ZipFile(bundle) as z:
        raw = z.read("t13_bundle_manifest.json")
        manifest = json.loads(raw)
        require(sha256(raw).hexdigest() == result["manifest_sha256"] and sorted(manifest["cases"]) == cases,
                "Sai manifest")
        require(json.loads(z.read("t13_reference.json")) == result["t9"], "Sai tham chiếu")
    checkpoint = K1/"t13_k1_checkpoint.zip"
    require(digest(checkpoint) == result["checkpoint_sha256"], "Sai checkpoint")
    require(digest(T9) == result["t9"]["source_sha256"], "Sai CSV T9")
    old = read_rows(T9)
    rows = read_rows(K1/"t13_nights.csv")
    base = {(r["case"], int(r["start_step"]), int(r["level"])):r for r in old}
    data = {(r["case"], int(r["start_step"]), r["branch"]):r for r in rows}
    nights = [(c, i) for c in sorted(cases+skipped) for i in STARTS]
    require(len(base) == len(old) == 432 and len(data) == len(rows) == 288 and len(nights) == 72,
            "Thiếu hoặc trùng khóa")
    errors = []
    picks = {}
    for c, i in nights:
        if c in skipped:
            require(base[c,i,0]["score_288"] == base[c,i,3]["score_288"], "M3 khác M0 ở ca bỏ qua")
            continue
        arms = [data[c,i,b] for b in BRANCHES]
        require(len({r["occupancy_sha"] for r in arms}) == 1, "Lệch lịch người")
        for r in arms:
            for field in FIELDS:
                a, b, total = [float(r[f"{field}_{w}"]) for w in WINDOWS]
                require(isfinite(total) and isclose(a+b, total, abs_tol=1e-10), "Sai tổng cửa sổ")
        for j, level in ((0,0),(1,3)):
            errors.append(abs(float(arms[j]["score_288"])/float(base[c,i,level]["score_288"])-1))
        picks[c,i] = min(BRANCHES, key=lambda b: float(data[c,i,b]["score_288"]))
    require(max(errors) <= 1e-6, "Không tái lập T9")

    def aggregate(keys):
        measured = [(c,i) for c,i in keys if c in cases]
        den = {w:fsum(float(base[c,i,0][f"score_{w}"]) for c,i in keys) for w in WINDOWS}
        table = {}
        for name in (*BRANCHES, "oracle"):
            deltas = {}
            for w in WINDOWS:
                def delta(c, i, f):
                    branch = picks[c,i] if name == "oracle" else name
                    col = f"{f}_{w}"
                    return float(data[c,i,branch][col])-float(data[c,i,"N0"][col])
                vals = {f:fsum(delta(c,i,f) for c,i in measured) for f in FIELDS}
                vals["score_pct"] = 100*vals["score"]/den[w] if den[w] else None
                deltas[str(w)] = vals
            table[name] = deltas
        best = min(BRANCHES[2:5], key=lambda b:table[b]["288"]["score"])
        return dict(n=len(keys), measured=len(measured), denominator=den, delta=table,
                    picks=Counter(picks[k] for k in measured), best_fixed=best,
                    ceiling_pct=-table["oracle"]["288"]["score_pct"])

    full = aggregate(nights)
    minus = aggregate([k for k in nights if k[0]!=FB])
    detail = {}
    for c in sorted(cases+skipped):
        sub = aggregate([k for k in nights if k[0]==c])
        sub["share_pct"] = 100*sub["delta"]["oracle"]["288"]["score"]/full["delta"]["oracle"]["288"]["score"]
        detail[c] = sub
    require(isclose(full["denominator"][288],result["t9"]["denominator_288"]), "Sai mẫu số")
    with np.load(K1/"t13_rooms.npz", allow_pickle=False) as npz:
        a = npz["rooms"]
    a = a[a["branch"]=="N0"]
    keys = list(zip(a["case"],a["start_step"],a["zone"]))
    require(len(keys)==len(set(keys)) and set(k[:2] for k in keys)==set(picks), "Lỗi khóa phòng")
    require(np.array_equal(a["actual_kwh"],a["truth_n0_kwh"]), "Lỗi tải thật N0")
    accuracy = {"all":forecast_metrics(a), "first":forecast_metrics(a[a["start_step"]==156]),
                "history":forecast_metrics(a[a["start_step"]!=156])}
    loop = {}
    for c,pair in closed.items():
        require(pair["v6"]["occupancy_sha"]==pair["v23c"]["occupancy_sha"] and
                all(p["steps"]==2592 for p in pair.values()), "Sai đối chứng vòng kín")
        loop[c] = {b:pair[b]["totals"]["score"]/2592 for b in ("v6","v23c")}
    loop["mean"] = {b:fsum(loop[c][b] for c in cases)/len(cases) for b in ("v6","v23c")}
    for pair in loop.values():
        pair["delta_pct"] = 100*(pair["v23c"]/pair["v6"]-1)
    require(full["ceiling_pct"] < 1, "Kết quả thay đổi, cần kiểm tra lại quyết định")
    best = full["best_fixed"]
    receipt = ROOT/"reports/tracks/t13_submission.json"
    notebook = ROOT/"kaggle_submission/v23c_t13_n2.ipynb"
    submission = json.loads(receipt.read_bytes())
    require(submission["ref"] == 59833911 and submission["status"] == "COMPLETE"
            and submission["sha256"] == digest(notebook), "Biên nhận không khớp bản nộp T13-N2")
    score = float(submission["public_score"])
    baseline = 0.00936  # v23c, docs/FLOW.md
    public = dict(submission=submission, baseline="v23c", baseline_source="docs/FLOW.md",
                  baseline_score=baseline, score=score, delta=round(score-baseline, 8),
                  delta_pct=round(100*(score/baseline-1), 6), target_reduction_pct=2,
                  target_met=score <= 0.98*baseline)
    require(not public["target_met"], "Cần xem lại kết luận T13")
    report = dict(ket_luan="Đóng T13, không đạt mục tiêu giảm 2% so với v23c. Không chạy K2.",
                  public_leaderboard=public, tran_pct=full["ceiling_pct"],
                  luat_nhan_qua=best, delta_luat_pct=full["delta"][best]["288"]["score_pct"],
                  so_dem_da_chay=48, so_ca_da_chay=8, seed=result["seed"], zero_delta_cases=skipped,
                  quy_uoc="Δ = nhánh trừ N0. Trần dương là mức giảm. Giữ lựa chọn 288 bước cho 420 bước.",
                  max_relative_error_t9=max(errors), fallbacks=sum(int(r["fallbacks"]) for r in rows),
                  checks=result["checks"], full=full, without_fairbanks_5=minus, cases=detail,
                  selected_288={f"{c}@{i}":b for (c,i),b in picks.items()}, forecast=accuracy, closed_loop=loop,
                  limitations=["Một seed", "Không có Minneapolis", "Chưa biết tỷ trọng khí hậu tập ẩn",
                               "K1 rẽ nhánh từ v6. Chỉ đo v23c + T13-N2 trên Public Leaderboard", "Tải phòng phân bổ theo lưu lượng"],
                  sha256={str(f.relative_to(ROOT).as_posix()) if f.is_relative_to(ROOT) else f.name:digest(f)
                          for f in [receipt, notebook, bundle, ROOT/"notebooks/t13_k1.ipynb", T9, checkpoint, K1/"t13_nights.csv",
                                    K1/"t13_rooms.npz", K1/"t13_k1_result.json", Path(__file__).resolve()]},
                  bundled_policy_sha256=manifest["files"]["research/energy/t13_policy.py"],
                  v23c_sha256=manifest["v23c_sha"], manifest_sha256=result["manifest_sha256"])
    (ROOT/"reports/tracks/t13.json").write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2)+"\n","utf8",newline="\n")
    print(f"Trần giảm {full['ceiling_pct']:.6f}%. {best} thay đổi {report['delta_luat_pct']:+.6f}%. Bác bỏ T13.")


if __name__ == "__main__":
    main()
