"""Kiểm kê trace có thể tái sử dụng cho các ca lỗi Iteration 2."""

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import yaml

from run_hybrid import validate_episode

ROOT = Path(__file__).resolve().parents[2]


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identify(row, selected):
    path = row["summary_path"]
    if row["source"] == "M4" and "/attempts/" in path:
        return path.split("/runs/", 1)[1].split("/", 1)[0]
    if row["source"] == "P5" and (f"/{selected}/finalist/" in path or "/transfer/" in path):
        return "hybrid_p5_selected"
    if row["source"] == "P4":
        return "hybrid_p4_default"
    if row["source"] == "P2" and row["policy"] == "pid_water":
        return "pid_water"
    return None


def audit(cases):
    steps = cases["steps"]
    inventory = read_rows(ROOT / "reports/research_iteration_2/r0_2/artifact_inventory.csv")
    m4 = read_rows(ROOT / "experiments/controllers/hybrid-m4-grouped-holdout-v1/per_scenario.csv")
    m4_scores = {(r["scenario"], r["policy_id"]): float(r["score"]) for r in m4}
    selected = yaml.safe_load((ROOT / "configs/controllers/hybrid-p5-v1-selected.yaml").read_text(encoding="utf-8"))["selected_trial_id"]
    result = []
    for scenario in cases["cases"]:
        for policy in cases["policies"]:
            rows = [
                row for row in inventory if row["scenario"] == scenario
                and int(row["steps"]) == steps and identify(row, selected) == policy
            ]
            if len(rows) > 1:
                raise ValueError(f"Nhiều lượt chính thức cho {scenario}/{policy}.")
            entry = {"scenario": scenario, "policy": policy, "coverage": "missing"}
            if rows:
                row = rows[0]
                path = ROOT / row["summary_path"]
                entry["summary_path"] = row["summary_path"]
                entry["summary_sha256"] = digest(path)
                entry["coverage"] = "score_only"
                if row["summary_kind"] == "compact_csv":
                    matches = [
                        r for r in read_rows(path)
                        if f"{r['building']}/{r['weather']}" == scenario
                        and r.get("policy", row["policy"]) == row["policy"]
                    ]
                    if len(matches) != 1:
                        raise ValueError(f"Không có đúng một điểm tổng hợp cho {scenario}/{policy}.")
                    entry["score"] = abs(float(matches[0]["total_reward"]) / steps)
                if row["trace_path"]:
                    summary, errors = validate_episode(path.parent, row["policy"], steps)
                    if errors:
                        raise ValueError(f"Trace lỗi {scenario}/{policy}: {errors}")
                    score = abs(summary["total_reward"] / steps)
                    if row["source"] == "M4" and not math.isclose(
                        score, m4_scores[(scenario, policy)], abs_tol=1e-12
                    ):
                        raise ValueError(f"Điểm M4 không khớp {scenario}/{policy}.")
                    entry.update(coverage="trace", score=score, files={})
                    for name in ("timeseries.csv", "reward_components.csv", "ahu_log.csv"):
                        csv_path = path.with_name(name)
                        with csv_path.open(encoding="utf-8-sig", newline="") as stream:
                            columns = next(csv.reader(stream))
                        entry["files"][name] = {"sha256": digest(csv_path), "columns": columns}
            result.append(entry)
    return result


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cases = yaml.safe_load(args.cases.read_text(encoding="utf-8"))
    for key in ("cases", "policies"):
        if len(set(cases[key])) != len(cases[key]):
            raise ValueError(f"Trùng định danh trong {key}.")
    rows = audit(cases)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Đã kiểm kê {len(rows)} tổ hợp kịch bản/controller.")


if __name__ == "__main__":
    main()
