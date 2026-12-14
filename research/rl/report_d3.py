"""Tóm tắt tám lượt D3 của R7, chỉ dùng thư viện chuẩn và hồ sơ đã lưu."""

import argparse
import csv
import io
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import fmean, quantiles

REPORTS = Path(__file__).resolve().parents[2] / "reports" / "research_iteration_2"
CASES = ("building_0721/denver_1", "building_0615/phoenix_7")
POLICIES = ("base_zero", "seed_11", "seed_23", "seed_47")


def summarize(episodes):
    """Mỗi ca có cùng trọng số. Tính chênh lệch trước khi làm tròn."""
    if set(episodes) != set(POLICIES):
        raise ValueError("Cần đúng Hybrid P5 và ba seed 11, 23, 47.")
    rows = {}
    for policy in POLICIES:
        runs = episodes[policy]
        if set(runs) != set(CASES):
            raise ValueError(f"{policy} thiếu hoặc thừa ca D3.")
        scores = []
        for case in CASES:
            run = runs[case]
            score = run["score"]
            if run["scenario"] != case or run["steps"] != 8640:
                raise ValueError(f"Sai ca hoặc thiếu bước ở {policy}, {case}.")
            if not isfinite(score) or score < 0:
                raise ValueError(f"Điểm không hợp lệ ở {policy}, {case}.")
            scores.append(score)
        rows[policy] = {
            "denver_1": scores[0],
            "phoenix_7": scores[1],
            "mean": fmean(scores),
            "p90": quantiles(scores, n=10, method="inclusive")[-1],
            "worst": max(scores),
        }
    base = rows["base_zero"]["mean"]
    if base <= 0:
        raise ValueError("Điểm nền phải dương để tính phần trăm thay đổi.")
    for row in rows.values():
        row["delta_pct"] = 100 * (row["mean"] / base - 1)
    return rows


def verify_decision(rows, gate):
    """Đối chiếu với tiêu chí R7 trên D3 trong splits-v2.yaml và pilot_gate."""
    base = rows["base_zero"]
    consistent = True
    for seed in POLICIES[1:]:
        row = rows[seed]
        saved = gate["seed_comparisons"][seed]
        for key in ("mean", "p90", "worst"):
            for actual, expected in ((row, saved["candidate"]), (base, saved["reference"])):
                if not isclose(actual[key], expected[key], rel_tol=1e-12):
                    raise ValueError(f"{seed} không khớp chỉ số {key}.")
        checks = {
            "mean": row["mean"] <= 0.95 * base["mean"],
            "p90": row["p90"] <= 1.05 * base["p90"],
            "worst": row["worst"] <= 1.10 * base["worst"],
        }
        if checks != saved["gates"] or all(checks.values()) != saved["pass"]:
            raise ValueError(f"{seed} không khớp hồ sơ kiểm tra ngưỡng.")
        consistent &= row["mean"] < base["mean"] and checks["p90"] and checks["worst"]
    best = min(POLICIES[1:], key=lambda name: rows[name]["mean"])
    passed = consistent and gate["seed_comparisons"][best]["pass"]
    expected = {
        "group": "D3",
        "every_seed_improves_and_respects_tails": consistent,
        "status": "PASS" if passed else "STOP",
        "selected_seed_policy": best if passed else None,
    }
    if any(gate[k] != v for k, v in expected.items()):
        raise ValueError("Quyết định tính lại không khớp hồ sơ D3.")


def as_csv(rows):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["policy", *rows["base_zero"]])
    for name, scores in rows.items():
        writer.writerow([name, *scores.values()])
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", action="store_true", help="In bảng CSV tính lại ra màn hình.")
    args = parser.parse_args()
    results = json.loads((REPORTS / "r7_3/d3_results.json").read_text(encoding="utf-8"))
    decision = json.loads((REPORTS / "r7_4/final_gate.json").read_text(encoding="utf-8"))
    rows = summarize(results["episodes"])
    verify_decision(rows, decision["gate"])
    table = as_csv(rows)
    if args.csv:
        print(table, end="")
        return
    if table != (REPORTS / "r7_4/d3_scores.csv").read_text(encoding="utf-8"):
        raise ValueError("Bảng CSV khác kết quả tính lại. Dùng --csv để đối chiếu.")
    print("Chính sách     Denver     Phoenix    Trung bình   So với P5")
    for name, row in rows.items():
        print(f"{name:12}  {row['denver_1']:.6f}   {row['phoenix_7']:.6f}"
              f"   {row['mean']:.6f}     {row['delta_pct']:+.2f}%")
    print(f"Đã đối chiếu 8 lượt, mỗi lượt 8.640 bước. Quyết định D3 = {decision['gate']['status']}")


if __name__ == "__main__":
    main()
