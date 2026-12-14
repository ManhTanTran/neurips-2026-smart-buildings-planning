"""Khóa finalist từ kết quả D4 rồi chấm D5 một lần."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import yaml

from continue_iteration2_rule_studies import validate_phase
from evaluate_iteration2 import FULL_STEPS, SPLIT, read_json, run_lock, sha256
from evaluate_structural_iteration2 import D5, verify_checksum
from run_hybrid import atomic_json
from run_structural_phases import INCUMBENT, r2_definition, run_study
from summarize_iteration2_baselines import metrics, paired

FINALIST = "finalist"


def read_d4(evidence, selected, definition):
    folder = Path(evidence["run_directory"])
    result_path, manifest_path = folder / "results.json", folder / "manifest.json"
    if sha256(result_path) != evidence["results_sha256"] or sha256(manifest_path) != evidence["manifest_sha256"]:
        raise ValueError("Artifact D4 đã đổi.")
    manifest, result = read_json(manifest_path), read_json(result_path)
    if manifest["group"] != "D4" or manifest["steps"] != FULL_STEPS or manifest["policies"][selected] != definition:
        raise ValueError("Bằng chứng D4 không khớp recipe đã chọn.")
    scores = result["metrics"][selected]["per_scenario"]
    records = [row for row in result["episodes"] if row["policy_id"] == selected]
    if len(scores) != 18 or len(records) != 18 or any(
        row["status"] != "validated" or row["steps"] != FULL_STEPS
        or row["manifest_sha256"] != evidence["manifest_sha256"] for row in records
    ):
        raise ValueError("D4 chưa đủ 18 kết quả.")
    if set(scores) != set(manifest["scenarios"]) or set(scores) != {row["scenario"] for row in records} or any(
        scores[row["scenario"]] != abs(row["total_reward"] / FULL_STEPS) for row in records
    ):
        raise ValueError("Score D4 chưa khớp episode.")
    return scores


def structural_finalist(base_path, phase_paths, split_hash):
    prior = base_path
    finalist, d4 = None, None
    for phase, path in zip(("R3", "R4", "R5"), phase_paths, strict=True):
        row = validate_phase(path, phase, prior, split_hash)
        selected = row["selected_policy"]
        if selected != INCUMBENT:
            finalist = row["selected_definition"]
            d4 = read_d4(row["evidence"]["D4"], selected, finalist)
        prior = path
    return finalist, d4


def residual_finalist(path, training_path, base_path, split_hash, expected_pairs, incumbent):
    report = read_json(path)
    gate = report["gate"]
    if gate["status"] == "STOP":
        if gate["group"] not in {"D3", "D4", "zero_residual"}:
            raise ValueError("R7 thiếu mốc gate STOP.")
        if gate["group"] == "zero_residual":
            base = read_json(base_path)
            if (report["locked_base_sha256"] != sha256(base_path)
                    or report["comparison_manifest_sha256"] != base["manifest_sha256"]
                    or report["failed_scenario"] not in report["scenarios"] or not report["reason"]):
                raise ValueError("Kết luận zero residual không khớp controller nền hoặc ca đã khóa.")
        else:
            identity = report["common_identity"]
            if (training_path is None or identity["training_manifest_sha256"] != sha256(training_path)
                    or identity["split_sha256"] != split_hash or identity["locked_base_sha256"] != sha256(base_path)):
                raise ValueError("Gate STOP pilot khác input đã khóa.")
        return None, None
    if gate["group"] != "D4" or gate["status"] != "PASS":
        raise ValueError("R7 phải có kết luận gate D4 hoặc trạng thái STOP rõ ràng.")
    if training_path is None:
        raise ValueError("Thiếu manifest train residual.")
    identity = report["common_identity"]
    if (
        identity["training_manifest_sha256"] != sha256(training_path)
        or identity["split_sha256"] != split_hash or identity["locked_base_sha256"] != sha256(base_path)
        or not gate["every_seed_improves_and_respects_tails"]
    ):
        raise ValueError("Kết quả R7 không khớp base, split hoặc checkpoint.")
    seed_id = gate["selected_seed_policy"]
    episodes = report["episodes"][seed_id]
    if set(episodes) != set(expected_pairs) or any(
        row["steps"] != FULL_STEPS or row["identity"]["training_manifest_sha256"] != sha256(training_path)
        for row in episodes.values()
    ):
        raise ValueError("R7 thiếu kết quả D4 trong subset pilot.")
    from_training, = [
        row for row in read_json(training_path)["seeds"] if f"seed_{row['seed']}" == seed_id
    ]
    path = Path(from_training["weights"]).resolve()
    weight_hash = sha256(path)
    if weight_hash != from_training["weight_sha256"] or any(
        row["identity"]["weight_sha256"] != weight_hash for row in episodes.values()
    ):
        raise ValueError("Checkpoint R7 không khớp.")
    return {
        "family": "residual", "base": incumbent, "weights": str(path), "weight_sha256": weight_hash,
    }, {pair: row["score"] for pair, row in episodes.items()}


def select_finalist(rule, rule_d4, residual, residual_d4, protocol):
    if residual is None:
        return rule, "rule_d4" if rule else "no_finalist"
    if rule is None:
        return residual, "residual_d4"
    pairs = set(residual_d4)
    if not pairs <= set(rule_d4):
        raise ValueError("Không thể so hai finalist trên cùng subset D4.")
    incumbent = metrics({pair: rule_d4[pair] for pair in pairs})
    candidate = metrics(residual_d4)
    if (
        candidate["mean"] < incumbent["mean"]
        and candidate["p90"] <= incumbent["p90"] * (1 + protocol["p90_max_relative_regression"])
        and candidate["worst"] <= incumbent["worst"] * (1 + protocol["worst_max_relative_regression"])
    ):
        return residual, "residual_wins_matched_d4_subset"
    return rule, "rule_kept_on_matched_d4_subset"


def gate_d5(scores, protocol):
    base = metrics(scores[INCUMBENT])
    if FINALIST not in scores:
        return {"status": "NO_FINALIST", "selected_policy": INCUMBENT, "metrics": {INCUMBENT: base}}
    candidate = metrics(scores[FINALIST])
    comparison = paired(scores[FINALIST], scores[INCUMBENT])
    checks = {
        "mean": candidate["mean"] <= base["mean"] * (1 - protocol["primary_min_relative_improvement"]) and base["mean"] > 0,
        "p90": candidate["p90"] <= base["p90"] * (1 + protocol["p90_max_relative_regression"]),
        "worst": candidate["worst"] <= base["worst"] * (1 + protocol["worst_max_relative_regression"]),
    }
    passed = all(checks.values())
    return {
        "status": "PASS" if passed else "KEEP_INCUMBENT",
        "selected_policy": FINALIST if passed else INCUMBENT,
        "metrics": {INCUMBENT: base, FINALIST: candidate}, "checks": checks, "paired": comparison,
    }


def write_d5_summary(path, gate, reason):
    rows = [
        "# R8.2 — Kết quả độc lập D5", "",
        f"Kết luận **{gate['status']}** sau {gate['episode_count']} lượt đủ {FULL_STEPS:,} bước.",
        f"Controller được giữ lại là `{gate['selected_policy']}`. Lý do khóa ứng viên là `{reason}`.", "",
        "| Policy | Mean | Median | P90 | Worst |", "|---|---:|---:|---:|---:|",
    ]
    for policy, row in gate["metrics"].items():
        rows.append(f"| `{policy}` | {row['mean']:.5f} | {row['median']:.5f} | {row['p90']:.5f} | {row['worst']:.5f} |")
    if "paired" in gate:
        pairing = gate["paired"]
        low, high = pairing["building_cluster_bootstrap_95"]
        rows.extend(["", f"Chênh lệch mean theo cặp là {pairing['mean_delta']:.5f}. Khoảng bootstrap 95% theo tòa nhà [{low:.5f}, {high:.5f}]."])
    rows.extend(["", "Điểm từng ca, gate, comfort, năng lượng, carbon và thời gian chạy nằm trong [quyết định](decision.json).", ""])
    path.write_text("\n".join(rows), encoding="utf-8")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--phase-results", type=Path, nargs=3, required=True)
    parser.add_argument("--r7-status", type=Path, required=True)
    parser.add_argument("--r7-training", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    root = args.output.resolve()
    split_hash = verify_checksum(SPLIT)
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
    protocol = split["protocol"]
    incumbent = r2_definition(read_json(args.base))
    rule, d4 = structural_finalist(args.base, args.phase_results, split_hash)
    residual, pilot_scores = residual_finalist(
        args.r7_status, args.r7_training, args.base, split_hash, split["splits"]["D4"]["r7_subset"], incumbent,
    )
    finalist, reason = select_finalist(rule, d4, residual, pilot_scores, protocol)
    definitions = {INCUMBENT: incumbent}
    if finalist is not None:
        definitions[FINALIST] = finalist
    selection = {
        "task": "R8.2", "split_sha256": split_hash, "d5_sha256": verify_checksum(D5), "reason": reason,
        "base_sha256": sha256(args.base),
        "candidate_receipt_sha256": {phase: sha256(p) for phase, p in zip(("R3", "R4", "R5"), args.phase_results, strict=True)},
        "r7_status_sha256": sha256(args.r7_status),
        "policies": definitions,
    }
    with run_lock(root / "final.lock"):
        lock = root / "finalist_lock.json"
        if lock.exists() and read_json(lock) != selection:
            raise ValueError("Finalist đã khóa trước khi mở D5.")
        if not lock.exists():
            atomic_json(lock, selection)
        if args.prepare_only:
            print(f"Đã khóa finalist D5: {reason}.")
            return
        scores, result, evidence = run_study(
            root / "d5", "R8.2", "D5", definitions, args.workers,
            provenance={"finalist_lock_sha256": sha256(lock), "d5_sha256": selection["d5_sha256"]},
        )
        gate = gate_d5(scores, protocol)
        gate.update(
            task="R8.2", evidence=evidence, locked_selection_sha256=sha256(lock),
            selected_definition=definitions[gate["selected_policy"]], episode_count=result["validated_count"],
            mean_components_per_step={
                policy: {
                    key: sum(r["components"][key] for r in result["episodes"] if r["policy_id"] == policy)
                    / (FULL_STEPS * len(scores[policy]))
                    for key in next(r["components"] for r in result["episodes"] if r["policy_id"] == policy)
                }
                for policy in scores
            },
            wall_seconds_by_policy={
                policy: sum(r["wall_seconds"] for r in result["episodes"] if r["policy_id"] == policy) for policy in scores
            },
        )
        decision = root / "decision.json"
        if decision.exists() and read_json(decision) != gate:
            raise ValueError("Kết luận D5 đã khóa khác kết quả hiện tại.")
        if not decision.exists():
            atomic_json(decision, gate)
        write_d5_summary(root / "benchmark.md", gate, reason)
        print(f"Đã chấm D5: {gate['status']}, {gate['episode_count']} lượt.")


if __name__ == "__main__":
    main()
