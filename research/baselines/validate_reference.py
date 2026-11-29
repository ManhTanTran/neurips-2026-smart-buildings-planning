"""Validate a frozen P2.2 baseline result tree without running the scorer."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RUN_DIR = ROOT / "experiments" / "baselines" / "baseline-reference-30x8640-v1"
DEFAULT_MANIFEST = DEFAULT_RUN_DIR / "manifest.json"
FROZEN_MANIFEST_SHA256 = "4259282cc0d4a3d658769f41a2a48c87c5b97e006463b35b13be79bb84019cfd"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def expected_index(
    manifest: dict[str, Any],
    scenario_keys: list[str] | None = None,
    policy_keys: list[str] | None = None,
    episode_keys: list[str] | None = None,
) -> set[tuple[str, str, str]]:
    if episode_keys:
        result: set[tuple[str, str, str]] = set()
        for key in episode_keys:
            parts = key.split("/")
            if len(parts) != 3:
                raise ValueError(f"Expected building/weather/policy episode key, got {key!r}")
            result.add((parts[0], parts[1], parts[2]))
        if len(result) != len(episode_keys):
            raise ValueError("Duplicate explicit episode keys")
        return result
    scenarios = scenario_keys or manifest["dataset"]["scenario_keys"]
    policies = policy_keys or manifest["policies"]["run_together"]
    if len(scenarios) != len(set(scenarios)):
        raise ValueError("Manifest contains duplicate scenario keys")
    return {
        (key.split("/", 1)[0], key.split("/", 1)[1], policy)
        for key in scenarios
        for policy in policies
    }


def _read_csv(path: Path, errors: list[str], expected_steps: int) -> list[dict[str, str]]:
    if not path.is_file():
        errors.append(f"missing artifact: {path.relative_to(ROOT)}")
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
    except (OSError, csv.Error, UnicodeError) as exc:
        errors.append(f"cannot read CSV {path.relative_to(ROOT)}: {exc}")
        return []
    if len(rows) != expected_steps:
        errors.append(
            f"{path.relative_to(ROOT)} has {len(rows)} rows; expected {expected_steps}"
        )
    return rows


def _finite_summary(summary: dict[str, Any], path: Path, errors: list[str]) -> None:
    for key, value in summary.items():
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)) and not math.isfinite(float(value)):
            errors.append(f"non-finite summary field {key} in {path.relative_to(ROOT)}")


def validate_episode(
    episode_dir: Path,
    expected_policy: str,
    expected_steps: int,
    errors: list[str],
) -> dict[str, Any] | None:
    summary_path = episode_dir / "summary.json"
    if not summary_path.is_file():
        errors.append(f"missing summary: {summary_path.relative_to(ROOT)}")
        return None
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"invalid JSON {summary_path.relative_to(ROOT)}: {exc}")
        return None
    if not isinstance(summary, dict):
        errors.append(f"summary is not an object: {summary_path.relative_to(ROOT)}")
        return None

    if summary.get("policy") != expected_policy:
        errors.append(f"policy field mismatch: {summary_path.relative_to(ROOT)}")
    if summary.get("total_steps") != expected_steps:
        errors.append(
            f"{summary_path.relative_to(ROOT)} total_steps={summary.get('total_steps')!r}; "
            f"expected {expected_steps}"
        )
    _finite_summary(summary, summary_path, errors)

    timeseries = _read_csv(episode_dir / "timeseries.csv", errors, expected_steps)
    for index, row in enumerate(timeseries, start=1):
        try:
            reward = float(row["reward"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"missing or invalid reward at row {index} in {episode_dir}")
            break
        if not math.isfinite(reward):
            errors.append(f"non-finite reward at row {index} in {episode_dir}")
            break

    reward_rows = _read_csv(
        episode_dir / "reward_components.csv", errors, expected_steps
    )
    for index, row in enumerate(reward_rows, start=1):
        for key, value in row.items():
            if key == "timestamp" or value in (None, ""):
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                errors.append(
                    f"non-numeric reward component {key} at row {index} in {episode_dir}"
                )
                break
            if not math.isfinite(number):
                errors.append(
                    f"non-finite reward component {key} at row {index} in {episode_dir}"
                )
                break

    _read_csv(episode_dir / "ahu_log.csv", errors, expected_steps)
    return summary


def validate_tree(
    run_dir: Path,
    manifest_path: Path,
    expected_steps: int | None = None,
    check_source: bool = True,
    scenario_keys: list[str] | None = None,
    policy_keys: list[str] | None = None,
    episode_keys: list[str] | None = None,
) -> dict[str, Any]:
    manifest = load_manifest(manifest_path)
    steps = expected_steps or manifest["simulation"]["steps_per_scenario"]
    expected = expected_index(manifest, scenario_keys, policy_keys, episode_keys)
    errors: list[str] = []
    manifest_hash = sha256(manifest_path)
    if manifest_hash != FROZEN_MANIFEST_SHA256:
        errors.append(
            "frozen manifest SHA-256 mismatch: "
            f"expected {FROZEN_MANIFEST_SHA256}, got {manifest_hash}"
        )
    actual_files = sorted(run_dir.glob("building_*/*/*/summary.json"))
    actual_items: set[tuple[str, str, str]] = set()
    duplicate_paths: list[str] = []
    actual_bytes = 0

    for summary_path in actual_files:
        key = (
            summary_path.parents[2].name,
            summary_path.parents[1].name,
            summary_path.parent.name,
        )
        if key in actual_items:
            duplicate_paths.append(str(summary_path))
        actual_items.add(key)
        actual_bytes += sum(
            item.stat().st_size
            for item in summary_path.parent.iterdir()
            if item.is_file()
        )
        if key not in expected:
            errors.append(f"unexpected episode path: {summary_path}")
            continue
        validate_episode(
            summary_path.parent,
            expected_policy=key[2],
            expected_steps=steps,
            errors=errors,
        )

    missing = sorted(expected - actual_items)
    if missing:
        errors.append(f"missing {len(missing)} expected policy-scenario summaries")
    if duplicate_paths:
        errors.append(f"duplicate summary paths: {duplicate_paths}")

    source_check: dict[str, Any] = {"checked": False}
    if check_source:
        starter = ROOT / "starter-kit"
        expected_commit = manifest["provenance"]["starter_kit_commit"]
        commit = subprocess.run(
            ["git", "-C", str(starter), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
        )
        status = subprocess.run(
            ["git", "-C", str(starter), "status", "--porcelain"],
            check=False,
            capture_output=True,
            text=True,
        )
        source_errors = []
        if commit.returncode or commit.stdout.strip() != expected_commit:
            source_errors.append(
                f"starter-kit HEAD mismatch (expected {expected_commit}, "
                f"got {commit.stdout.strip()!r})"
            )
        if status.returncode or status.stdout.strip():
            source_errors.append("starter-kit working tree is not clean")
        for relative, expected_hash in manifest["provenance"]["source_sha256"].items():
            file_path = starter / relative
            if not file_path.is_file():
                source_errors.append(f"missing frozen source file: {relative}")
            elif sha256(file_path) != expected_hash:
                source_errors.append(f"frozen source hash mismatch: {relative}")
        errors.extend(source_errors)
        source_check = {
            "checked": True,
            "head": commit.stdout.strip(),
            "working_tree_clean": not bool(status.stdout.strip()),
            "errors": source_errors,
        }

    return {
        "run_id": manifest["run_id"],
        "results_dir": str(run_dir),
        "manifest_sha256": manifest_hash,
        "expected_steps_per_episode": steps,
        "expected_episode_count": len(expected),
        "actual_summary_count": len(actual_files),
        "completed_episode_count": len(expected & actual_items),
        "missing_episode_count": len(missing),
        "output_bytes": actual_bytes,
        "source_integrity": source_check,
        "passed": not errors,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--expected-steps", type=int)
    parser.add_argument(
        "--scenario",
        action="append",
        dest="scenario_keys",
        help="Expected building/weather pair; repeat to validate smoke or pilot subsets.",
    )
    parser.add_argument(
        "--policy",
        action="append",
        dest="policy_keys",
        help="Expected policy; repeat to validate a policy subset.",
    )
    parser.add_argument(
        "--episode",
        action="append",
        dest="episode_keys",
        help="Explicit expected episode key building/weather/policy; repeat for exact subsets.",
    )
    parser.add_argument("--skip-source-check", action="store_true")
    parser.add_argument("--write-json", type=Path)
    args = parser.parse_args()
    if args.episode_keys and (args.scenario_keys or args.policy_keys):
        parser.error("Use --episode by itself, or use --scenario/--policy for a cross-product subset")

    report = validate_tree(
        args.run_dir.resolve(),
        args.manifest.resolve(),
        expected_steps=args.expected_steps,
        check_source=not args.skip_source_check,
        scenario_keys=args.scenario_keys,
        policy_keys=args.policy_keys,
        episode_keys=args.episode_keys,
    )
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.write_json:
        args.write_json.parent.mkdir(parents=True, exist_ok=True)
        args.write_json.write_text(rendered + "\n", encoding="utf-8")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
