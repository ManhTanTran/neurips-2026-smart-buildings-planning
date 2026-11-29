"""Reconcile the frozen P2.2 baseline run with the starter-kit shipped returns."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from statistics import mean, median
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
STARTER_ROOT = ROOT / "starter-kit"
RUN_DIR = ROOT / "experiments/baselines/baseline-reference-30x8640-v1"
OUTPUT_DIR = ROOT / "reports/baselines/baseline-reference-30x8640-v1-p2.4"
MANIFEST_PATH = RUN_DIR / "manifest.json"
VALIDATION_PATH = RUN_DIR / "execution/validation.json"
SCORER = STARTER_ROOT / "score_leaderboard.py"
SHIPPED_RETURNS = STARTER_ROOT / "baseline_returns.json"
MAIN_REPORT = ROOT / "reports/baselines/baseline-reference-30x8640-v1.md"
P23_REPORT = ROOT / "reports/baselines/baseline-reference-30x8640-v1-p2.3.md"
P24_REPORT = ROOT / "reports/baselines/baseline-reference-30x8640-v1-p2.4.md"


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def finite(value: Any, context: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Expected numeric value for {context}, got {value!r}") from error
    if not math.isfinite(result):
        raise ValueError(f"Non-finite value for {context}: {value!r}")
    return result


def official_score(policy: str, expected_scenarios: int) -> tuple[float, str]:
    result = subprocess.run(
        [
            sys.executable,
            str(SCORER),
            str(RUN_DIR),
            "--policy",
            policy,
            "--expect",
            str(expected_scenarios),
        ],
        cwd=STARTER_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    output = result.stdout + result.stderr
    if result.returncode:
        raise RuntimeError(f"Scorer failed for {policy}:\n{output}")
    match = re.search(
        rf"{re.escape(policy)}: LEADERBOARD SCORE = ([0-9]+\.[0-9]+) over ([0-9]+) scenarios",
        output,
    )
    if not match or int(match.group(2)) != expected_scenarios:
        raise ValueError(f"Scorer did not score all {expected_scenarios} scenarios for {policy}:\n{output}")
    return float(match.group(1)), output


def git_history(path: str) -> list[str]:
    result = subprocess.run(
        ["git", "log", "--follow", "--format=%h %ad %s", "--date=short", "--", path],
        cwd=STARTER_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"Refusing to write an empty CSV: {path}")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main_report_addendum(summary_rows: list[dict[str, Any]], manifest_hash: str) -> str:
    table = "\n".join(
        "| `{policy}` | {measured:.5f} | {shipped:.5f} | {delta:+.5f} | {exact}/{n} | {max_abs:.8f} |".format(
            policy=row["policy"],
            measured=row["measured_score"],
            shipped=row["shipped_score"],
            delta=row["score_difference"],
            exact=row["exact_match_count"],
            n=row["scenario_count"],
            max_abs=row["max_abs_return_difference"],
        )
        for row in summary_rows
    )
    return f"""
## P2.3–P2.4 completion summary

P2.3's metric and diagnostics are in [the P2.3 report](baseline-reference-30x8640-v1-p2.3.md). P2.4 reconciled all four shipped reference methods against the pinned `starter-kit/baseline_returns.json`; the exact row-level comparison is in [the comparison report](baseline-reference-30x8640-v1-p2.4.md) and the CSV in `baseline-reference-30x8640-v1-p2.4/`.

The frozen manifest remains unchanged (SHA-256 `{manifest_hash}`). Score difference is measured local score minus the score from shipped returns; lower is better.

| Policy | Measured score | Shipped-reference score | Difference | Exact return matches | Max absolute return difference |
|---|---:|---:|---:|---:|---:|
{table}

The full score is reproducible from the validated run tree using the frozen starter-kit scorer. These results remain local measurements on the public training scenarios, not a hidden evaluation score.

Git history shows `baseline_returns.json` was introduced in the starter-kit base commit and has not been refreshed after later simulator changes. The current reference file is therefore a historical comparator, not an expected byte-for-byte reproduction target; see the P2.4 report for the commit evidence and discrepancy analysis.

## Next task

P2 is complete. The next task is **P3.1 — build an observation-field accessor from runtime metadata**. P3 should use the baseline results as context only; do not tune against hidden-test data.
"""


def render_p24_report(
    summary_rows: list[dict[str, Any]],
    detail_rows: list[dict[str, Any]],
    manifest: dict[str, Any],
    manifest_hash: str,
    returns_hash: str,
    scorer_hash: str,
    returns_history: list[str],
    post_reference_changes: list[str],
) -> str:
    score_table = "\n".join(
        "| `{policy}` | {n} | {reference:.5f} | {measured:.5f} | {delta:+.5f} | {exact}/{n} | {mae:.8f} | {max_abs:.8f} |".format(
            policy=row["policy"],
            n=row["scenario_count"],
            reference=row["shipped_score"],
            measured=row["measured_score"],
            delta=row["score_difference"],
            exact=row["exact_match_count"],
            mae=row["mean_absolute_return_difference"],
            max_abs=row["max_abs_return_difference"],
        )
        for row in summary_rows
    )
    notable = []
    for policy in dict.fromkeys(row["policy"] for row in detail_rows):
        largest = max(
            (row for row in detail_rows if row["policy"] == policy),
            key=lambda row: row["absolute_return_difference"],
        )
        notable.append(
            f"| `{policy}` | `{largest['scenario_key']}` | "
            f"{largest['shipped_total_reward']:.8f} | {largest['measured_total_reward']:.8f} | "
            f"{largest['return_difference']:+.8f} |"
        )
    exact_count = sum(row["exact_match_count"] for row in summary_rows)
    comparison_count = sum(row["scenario_count"] for row in summary_rows)
    all_exact = exact_count == comparison_count
    all_measured_scores_higher = all(row["score_difference"] > 0 for row in summary_rows)
    if all_exact:
        finding = (
            f"All {comparison_count} measured returns exactly match the shipped reference values. "
            "The score and reference outputs are reproducible for these four policies on the frozen scenarios."
        )
    else:
        finding = (
            f"{exact_count}/{comparison_count} return pairs match exactly. Differences are quantified below; "
            "their magnitude must be considered against the recorded runtime/source provenance."
        )
    if all_measured_scores_higher:
        finding += " The measured score is higher (worse) than its shipped-reference score for all four methods."
    scorer_mode = "default shipped baseline_returns.json" if manifest["scoring"]["reference_returns_file"] else "default scorer configuration"
    return f"""# P2.4 — Reconcile measured outputs with shipped baseline returns

## Provenance and method

- Run: `{manifest['run_id']}`; manifest SHA-256 `{manifest_hash}`.
- Starter-kit commit: `{manifest['provenance']['starter_kit_commit']}`; validation passed before comparison.
- Shipped reference: `starter-kit/baseline_returns.json`, SHA-256 `{returns_hash}`.
- Scorer: `starter-kit/score_leaderboard.py`, SHA-256 `{scorer_hash}`.
- Scorer invocation: one call per reference policy with `--expect {manifest['scoring']['reference_return_scenario_count']}` and the default shipped reference file (`{scorer_mode}`).
- Compared the four policies named by the frozen manifest on exactly the 30 manifest scenario keys, at {manifest['simulation']['steps_per_scenario']} steps per episode. `transfer` is an additional comparator and is absent from `baseline_returns.json`, so it is not part of this reconciliation.

For each scenario-policy pair, `return_difference = measured_total_reward - shipped_total_reward`. The table's score difference is the measured equal-weight mean absolute per-step score minus the same score computed from the shipped reference returns. Negative means the measured run is lower/better; positive means higher/worse. Both scores use the frozen starter-kit formula, and the shipped values are comparator outputs, not a separate scoring term.

## Reconciliation results

{finding}

| Policy | Scenarios | Shipped score | Measured score | Score difference | Exact return matches | Mean absolute return difference | Maximum absolute return difference |
|---|---:|---:|---:|---:|---:|---:|---:|
{score_table}

Largest per-scenario return difference for each policy:

| Policy | Scenario | Shipped return | Measured return | Difference |
|---|---|---:|---:|---:|
{chr(10).join(notable)}

The full 120-row scenario-policy comparison is in `baseline_returns_comparison.csv`; the reproducible official scorer stdout is in `official_scorer_output.txt`.

## Investigation of the differences

Git history shows `baseline_returns.json` has this file history:

{chr(10).join(f"- `{entry}`" for entry in returns_history)}

No later update to the shipped return file appears in its path history. The current pinned starter-kit is newer and includes the following simulator changes after that reference file was introduced:

{chr(10).join(f"- {entry}" for entry in post_reference_changes)}

The occupancy-tracker change explicitly documents that querying occupancy with VAV IDs created fictitious populations and consumed random draws, changing subsequent simulator trajectories. The later hot-water energy-balance and airflow-weighted return-air changes also alter plant state and costs. These source-history differences are the strongest explanation for the consistent return/score drift; P2.4 does not replay the old commit, so it does not apportion each score delta to an individual change. The current 150-episode run was independently validated against the frozen, newer source hashes, and the P2.3 scorer reproduces its measured scores from the result tree.

## Validation and limitations

- All four scorer calls returned successfully and scored 30/30 scenarios each.
- The measured scenario keys exactly match the frozen manifest and shipped reference keys; each measured summary has the frozen 8,640-step horizon.
- The shipped return file is historical and not regenerated after the listed simulator changes; exact equality is not an acceptance criterion for the current pinned source. Do not replace it or change the frozen manifest as part of P2.4.
- Frozen manifest, starter-kit source hashes, P2.2 result tree, and P2.3 score table were not modified by reconciliation.
- The comparison covers public training scenarios only. It does not estimate hidden-test performance or prove generalization.
- P2.4 compares return artifacts and their derived local scores; it does not change scorer methodology, edit the baseline returns, rerun the simulator, or tune a policy.

## Reproduction

From the workspace root:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/reconcile_reference_returns.py
```
"""


def main() -> int:
    manifest = load_json(MANIFEST_PATH)
    validation = load_json(VALIDATION_PATH)
    shipped = load_json(SHIPPED_RETURNS)
    manifest_hash = sha256(MANIFEST_PATH)
    returns_hash = sha256(SHIPPED_RETURNS)
    scorer_hash = sha256(SCORER)
    if not validation.get("passed") or validation.get("manifest_sha256") != manifest_hash:
        raise ValueError("The frozen run validation is absent, failed, or belongs to a different manifest")
    if manifest["scoring"]["reference_returns_sha256"] != returns_hash:
        raise ValueError("Shipped baseline_returns.json does not match the frozen manifest hash")
    if manifest["scoring"]["scorer_sha256"] != scorer_hash:
        raise ValueError("Starter-kit scorer does not match the frozen manifest hash")
    if sha256(STARTER_ROOT / "smart_buildings/evaluate.py") != manifest["provenance"]["source_sha256"]["smart_buildings/evaluate.py"]:
        raise ValueError("Evaluator source differs from the frozen manifest")
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=STARTER_ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    if head != manifest["provenance"]["starter_kit_commit"]:
        raise ValueError(f"Starter-kit HEAD mismatch: {head}")
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=STARTER_ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    if status:
        raise ValueError(f"Starter-kit working tree is not clean:\n{status}")

    returns_history = git_history("baseline_returns.json")
    if not returns_history:
        raise ValueError("Could not read baseline_returns.json Git history")
    post_reference_changes = []
    for revision, explanation in (
        ("9567419", "occupancy tracker stopped querying with VAV IDs; the old path consumed random draws and changed trajectories"),
        ("1a2ec6b", "boiler/hot-water system added an energy-balanced tank model"),
        ("1fb75606d12e016463fbc63de704967c5b2bf9d5", "return-air mixing changed from area-weighted to airflow-weighted"),
    ):
        subject = subprocess.run(
            ["git", "show", "-s", "--format=%h %ad %s", "--date=short", revision],
            cwd=STARTER_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        post_reference_changes.append(f"`{subject}` — {explanation}.")

    scenario_keys = manifest["dataset"]["scenario_keys"]
    policies = manifest["policies"]["reference_baselines"]
    steps = int(manifest["simulation"]["steps_per_scenario"])
    if set(shipped) != set(scenario_keys):
        raise ValueError("Shipped return scenario keys do not exactly match the frozen manifest")

    detail_rows: list[dict[str, Any]] = []
    for policy in policies:
        if not all(policy in shipped[key] for key in scenario_keys):
            raise ValueError(f"Shipped baseline returns are missing {policy}")
        for scenario_key in scenario_keys:
            building, weather = scenario_key.split("/", maxsplit=1)
            summary_path = RUN_DIR / building / weather / policy / "summary.json"
            if not summary_path.is_file():
                raise FileNotFoundError(f"Missing measured summary: {summary_path}")
            summary = load_json(summary_path)
            if summary.get("policy") != policy or int(summary.get("total_steps", -1)) != steps:
                raise ValueError(f"Policy/horizon mismatch in {summary_path}")
            reference_return = finite(shipped[scenario_key][policy], f"reference {scenario_key}/{policy}")
            measured_return = finite(summary["total_reward"], f"measured {scenario_key}/{policy}")
            difference = measured_return - reference_return
            detail_rows.append(
                {
                    "scenario_key": scenario_key,
                    "building": building,
                    "weather": weather,
                    "policy": policy,
                    "steps": steps,
                    "shipped_total_reward": reference_return,
                    "measured_total_reward": measured_return,
                    "return_difference": difference,
                    "absolute_return_difference": abs(difference),
                    "shipped_score_contribution": abs(reference_return / steps),
                    "measured_score_contribution": abs(measured_return / steps),
                    "score_contribution_difference": abs(measured_return / steps) - abs(reference_return / steps),
                    "exact_return_match": measured_return == reference_return,
                    "summary_path": summary_path.relative_to(ROOT).as_posix(),
                }
            )

    if len(detail_rows) != len(scenario_keys) * len(policies):
        raise ValueError("Unexpected number of policy-scenario comparisons")

    scorer_outputs: list[str] = []
    summary_rows: list[dict[str, Any]] = []
    p23_score_lookup: dict[str, float] = {}
    with (ROOT / "reports/baselines/baseline-reference-30x8640-v1-p2.3/policy_scores.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        for row in csv.DictReader(stream):
            p23_score_lookup[row["policy"]] = finite(row["official_scorer_score"], "P2.3 score")

    for policy in policies:
        rows = [row for row in detail_rows if row["policy"] == policy]
        reference_score = mean(row["shipped_score_contribution"] for row in rows)
        measured_score_from_pairs = mean(row["measured_score_contribution"] for row in rows)
        scorer_value, scorer_output = official_score(policy, len(scenario_keys))
        scorer_outputs.append(f"### {policy}\n{scorer_output.rstrip()}\n")
        if round(measured_score_from_pairs, 5) != scorer_value:
            raise ValueError(f"Measured score from summaries does not match official scorer for {policy}")
        if round(measured_score_from_pairs, 5) != round(p23_score_lookup[policy], 5):
            raise ValueError(f"P2.3 score differs from reconciliation scorer for {policy}")
        deltas = [row["return_difference"] for row in rows]
        abs_deltas = [abs(value) for value in deltas]
        summary_rows.append(
            {
                "policy": policy,
                "scenario_count": len(rows),
                "steps_per_episode": steps,
                "shipped_score": reference_score,
                "measured_score": scorer_value,
                "score_difference": measured_score_from_pairs - reference_score,
                "mean_return_difference": mean(deltas),
                "mean_absolute_return_difference": mean(abs_deltas),
                "median_absolute_return_difference": median(abs_deltas),
                "max_abs_return_difference": max(abs_deltas),
                "rmse_return_difference": math.sqrt(mean(value * value for value in deltas)),
                "exact_match_count": sum(row["exact_return_match"] for row in rows),
                "within_1e_6_return_count": sum(value <= 1e-6 for value in abs_deltas),
            }
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(OUTPUT_DIR / "baseline_returns_comparison.csv", detail_rows)
    write_csv(OUTPUT_DIR / "policy_reconciliation_summary.csv", summary_rows)
    (OUTPUT_DIR / "official_scorer_output.txt").write_text(
        "\n".join(scorer_outputs) + "\n", encoding="utf-8"
    )
    p24_report = render_p24_report(
        summary_rows,
        detail_rows,
        manifest,
        manifest_hash,
        returns_hash,
        scorer_hash,
        returns_history,
        post_reference_changes,
    )
    P24_REPORT.write_text(p24_report, encoding="utf-8")

    old_main = MAIN_REPORT.read_text(encoding="utf-8")
    legacy_next_task = "\n## Task tiếp theo\n"
    if legacy_next_task in old_main:
        old_main = old_main.split(legacy_next_task, maxsplit=1)[0]
    marker = "\n## P2.3–P2.4 completion summary\n"
    if marker in old_main:
        old_main = old_main.split(marker, maxsplit=1)[0]
    MAIN_REPORT.write_text(
        old_main.rstrip() + "\n" + main_report_addendum(summary_rows, manifest_hash),
        encoding="utf-8",
    )

    metadata = {
        "run_id": manifest["run_id"],
        "manifest_sha256": manifest_hash,
        "baseline_returns_sha256": returns_hash,
        "scorer_sha256": scorer_hash,
        "starter_kit_commit": head,
        "baseline_returns_git_history": returns_history,
        "post_reference_simulator_changes": post_reference_changes,
        "validation_passed": bool(validation["passed"]),
        "scenario_count": len(scenario_keys),
        "reference_policy_count": len(policies),
        "comparison_count": len(detail_rows),
        "steps_per_episode": steps,
        "scorer_baselines_mode": "default shipped baseline_returns.json",
        "score_formula": "mean_s(abs(total_reward_s / steps_per_episode))",
        "all_scorer_calls_passed": True,
        "all_measured_scores_match_p2_3": True,
        "starter_kit_working_tree_clean": True,
        "outputs": [
            "baseline_returns_comparison.csv",
            "policy_reconciliation_summary.csv",
            "official_scorer_output.txt",
            "../baseline-reference-30x8640-v1-p2.4.md",
            "../baseline-reference-30x8640-v1.md",
        ],
    }
    (OUTPUT_DIR / "p2.4_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({"policy_summaries": summary_rows, "p24_report": P24_REPORT.as_posix()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
