"""Freeze provenance and the exact scenario set for a Phase 4 hybrid run."""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
sys.path.insert(0, str(STARTER))
from smart_buildings.baselines.hybrid_policy import HybridControllerConfig  # noqa: E402

P2_RUN = ROOT / "experiments/baselines/baseline-reference-30x8640-v1"
P2_MANIFEST = P2_RUN / "manifest.json"
P2_STATUS = P2_RUN / "execution/status.json"
P2_VALIDATION = P2_RUN / "execution/validation.json"
DEFAULT_RUN_DIR = ROOT / "experiments/controllers/hybrid-p4-v1"
BASELINE_POLICIES = ("bang_bang", "fixed_setpoint", "pid", "pid_water")
POLICY_SOURCES = (
    "smart_buildings/baselines/policy_features.py",
    "smart_buildings/baselines/hybrid_policy.py",
    "smart_buildings/baselines/hybrid_policy_test.py",
    "smart_buildings/evaluate.py",
    "smart_buildings/training_set.yaml",
    "pyproject.toml",
    "uv.lock",
    "score_leaderboard.py",
    "baseline_returns.json",
)
EXTERNAL_SOURCES = (
    "research/baselines/evaluate_hybrid.py",
    "research/controllers/analyze_hybrid_ablations.py",
    "research/controllers/prepare_hybrid_manifest.py",
    "research/controllers/run_hybrid.py",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_output(*args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(STARTER), *args],
        capture_output=True,
        check=True,
        text=True,
    )
    return result.stdout.strip()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def scenario_keys_from_training_set() -> list[str]:
    data = yaml.safe_load(
        (STARTER / "smart_buildings/training_set.yaml").read_text(encoding="utf-8")
    )
    scenarios = data.get("scenarios") if isinstance(data, dict) else None
    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError("training_set.yaml must contain a non-empty scenarios list.")
    keys = [f"{item['building']}/{item['weather']}" for item in scenarios]
    if len(keys) != len(set(keys)):
        raise ValueError("training_set.yaml contains duplicate scenario pairs.")
    return keys


def load_measured_baseline_returns(
    scenario_keys: list[str],
) -> dict[str, dict[str, float]]:
    status = read_json(P2_STATUS)
    validation = read_json(P2_VALIDATION)
    p2_manifest = read_json(P2_MANIFEST)
    if status.get("status") != "completed" or not validation.get("passed"):
        raise RuntimeError("P2.2 full results must validate before P4 comparison.")
    if p2_manifest["simulation"]["steps_per_scenario"] != 8640:
        raise RuntimeError("P2.2 reference run is not at the 8,640-step horizon.")

    returns: dict[str, dict[str, float]] = {}
    for key in scenario_keys:
        building, weather = key.split("/", 1)
        per_policy: dict[str, float] = {}
        for policy in BASELINE_POLICIES:
            summary_path = P2_RUN / building / weather / policy / "summary.json"
            summary = read_json(summary_path)
            if summary.get("total_steps") != 8640:
                raise RuntimeError(f"P2.2 episode has wrong horizon: {summary_path}")
            total_reward = float(summary["total_reward"])
            if not math.isfinite(total_reward):
                raise RuntimeError(f"P2.2 episode reward is not finite: {summary_path}")
            per_policy[policy] = total_reward
        returns[key] = per_policy
    return returns


def atomic_write(path: Path, contents: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(contents, encoding="utf-8", newline="\n")
    temporary.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument(
        "--scenario",
        action="append",
        help="Restrict to an exact public training pair; repeat for pilot/ablation runs.",
    )
    parser.add_argument(
        "--run-kind",
        choices=("full", "pilot", "ablation"),
        default="full",
    )
    parser.add_argument("--steps", type=int, default=8640)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--controller-config-json",
        help="JSON object overriding the default controller config; frozen into the manifest.",
    )
    args = parser.parse_args()

    run_dir = args.run_dir.resolve()
    if run_dir.exists() and any(run_dir.iterdir()):
        parser.error(f"Refusing to overwrite non-empty run directory: {run_dir}")
    if not 1 <= args.workers <= 4:
        parser.error("--workers must be between 1 and 4")
    if args.steps <= 0:
        parser.error("--steps must be positive")

    training_keys = scenario_keys_from_training_set()
    p2_manifest = read_json(P2_MANIFEST)
    p2_keys = p2_manifest["dataset"]["scenario_keys"]
    if training_keys != p2_keys:
        raise RuntimeError("Current training_set.yaml differs from the frozen P2.1 keys.")
    requested_keys = args.scenario or training_keys
    if len(requested_keys) != len(set(requested_keys)):
        parser.error("scenario list contains duplicates")
    unknown_keys = set(requested_keys) - set(training_keys)
    if unknown_keys:
        parser.error(f"scenarios are not in the public training manifest: {sorted(unknown_keys)}")
    if args.run_kind == "full" and requested_keys != training_keys:
        parser.error("a full run must use the exact ordered training manifest")
    if args.run_kind == "full" and args.steps != 8640:
        parser.error("the full P4.5 run must use 8,640 steps")

    try:
        config_overrides = json.loads(args.controller_config_json or "{}")
        if not isinstance(config_overrides, dict):
            raise ValueError("controller config must be a JSON object")
        defaults = dataclasses.asdict(HybridControllerConfig())
        controller_config = dataclasses.asdict(
            HybridControllerConfig(**{**defaults, **config_overrides})
        )
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        parser.error(f"invalid controller config: {exc}")

    baseline_returns = load_measured_baseline_returns(requested_keys)
    baseline_path = run_dir / "execution/measured_baseline_returns.json"
    baseline_text = json.dumps(baseline_returns, indent=2, ensure_ascii=False) + "\n"
    atomic_write(baseline_path, baseline_text)

    source_hashes = {
        relative: sha256(STARTER / relative) for relative in POLICY_SOURCES
    }
    external_hashes = {
        relative: sha256(ROOT / relative) for relative in EXTERNAL_SOURCES
    }
    config_hashes = {
        key: sha256(
            STARTER
            / "smart_buildings/training_scenarios"
            / key.split("/", 1)[0]
            / key.split("/", 1)[1]
            / "config.gin"
        )
        for key in requested_keys
    }
    starter_status = git_output("status", "--porcelain")
    manifest = {
        "schema_version": 1,
        "run_id": run_dir.name,
        "run_kind": args.run_kind,
        "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "purpose": "P4.5 full-horizon comparison of the rule-based hybrid policy.",
        "policy": {
            "key": "hybrid",
            "class": "smart_buildings.baselines.hybrid_policy.HybridHVACPolicy",
            "config": controller_config,
            "action_mapping_source": "runtime building_meta_data and action_spec",
        },
        "provenance": {
            "starter_kit_remote": git_output("remote", "get-url", "origin"),
            "starter_kit_commit": git_output("rev-parse", "HEAD"),
            "starter_kit_branch": git_output("branch", "--show-current"),
            "starter_kit_working_tree_porcelain": starter_status,
            "starter_kit_working_tree_clean": not bool(starter_status),
            "source_sha256": source_hashes,
            "external_source_sha256": external_hashes,
            "scenario_config_sha256": config_hashes,
            "training_set_sha256": source_hashes["smart_buildings/training_set.yaml"],
            "interface_inventory_sha256": sha256(
                ROOT / "reports/eda/interface_inventory.json"
            ),
        },
        "environment": {
            "python_version": sys.version.split()[0],
            "python_requirement": ">=3.12",
            "uv_project_environment": str(
                Path(tempfile.gettempdir()) / "smart-buildings-baseline-ref-v1-env"
            ),
            "uv_version": subprocess.run(
                ["uv", "--version"], capture_output=True, check=True, text=True
            ).stdout.strip(),
            "uv_lock_sha256": sha256(STARTER / "uv.lock"),
        },
        "dataset": {
            "manifest": "starter-kit/smart_buildings/training_set.yaml",
            "scenario_keys": requested_keys,
            "scenario_count": len(requested_keys),
            "split": (
                "full public training manifest; descriptive comparison only"
                if args.run_kind == "full"
                else "explicit subset of public training pairs; diagnostic only"
            ),
            "hidden_test_data_used": False,
            "cross_product_used": False,
        },
        "simulation": {
            "steps_per_scenario": args.steps,
            "control_timestep_seconds": 300,
            "episode_days": 30 if args.steps == 8640 else None,
            "expected_scenario_count": len(requested_keys),
            "expected_episode_count": len(requested_keys),
        },
        "comparison": {
            "reference_run_id": p2_manifest["run_id"],
            "reference_manifest_sha256": sha256(P2_MANIFEST),
            "reference_validation_sha256": sha256(P2_VALIDATION),
            "measured_returns_file": str(baseline_path.relative_to(ROOT)),
            "measured_returns_sha256": sha256(baseline_path),
            "baseline_policies": list(BASELINE_POLICIES),
            "metric": "equal-weight mean over scenarios of abs(total_reward / 8640)",
            "lower_is_better": True,
            "score_enabled": args.run_kind == "full",
        },
        "outputs": {
            "results_dir": str(run_dir.relative_to(ROOT)),
            "summary_path_pattern": "building_<id>/<weather>/hybrid/summary.json",
            "execution_dir": str((run_dir / "execution").relative_to(ROOT)),
        },
        "execution_plan": {
            "workers": args.workers,
            "resume_valid_completed_episodes": True,
            "staging_then_promote": True,
            "save_video": False,
        },
    }
    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    manifest_path = run_dir / "manifest.json"
    atomic_write(manifest_path, manifest_text)
    atomic_write(
        run_dir / "manifest.sha256",
        sha256(manifest_path) + "  manifest.json\n",
    )
    print(
        json.dumps(
            {
                "run_id": manifest["run_id"],
                "manifest": str(manifest_path),
                "manifest_sha256": sha256(manifest_path),
                "scenario_count": len(requested_keys),
                "steps_per_scenario": args.steps,
                "expected_episode_count": len(requested_keys),
                "workers": args.workers,
                "run_kind": args.run_kind,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
