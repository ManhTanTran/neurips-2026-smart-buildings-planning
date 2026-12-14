"""Chạy và đối chiếu các episode Iteration 2 qua evaluator chính thức."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import yaml

from run_hybrid import ROOT, STARTER, append_event, atomic_json, git_output, sha256, utc_now, validate_episode

PIN = "1fb75606d12e016463fbc63de704967c5b2bf9d5"
FULL_STEPS = 8640
P5 = ROOT / "configs/controllers/hybrid-p5-v1-selected.yaml"
CONFIG_DIR = ROOT / "configs/research_iteration_2"
SPLIT = CONFIG_DIR / "splits-v2.yaml"
SCENARIOS = STARTER / "smart_buildings/training_scenarios"
WRAPPER = ROOT / "research/baselines/evaluate_hybrid.py"
PI_ENTRYPOINT = Path(__file__).with_name("iteration2_policy_entrypoint.py").resolve()
PI_IDS = {"reference_zone_pi", "zone_pi_offhours"}
LEGACY_SOURCE = ROOT / "experiments/research-iteration-2/evaluate_iteration2_v1.py"
ARTIFACTS = ("summary.json", "timeseries.csv", "reward_components.csv", "ahu_log.csv")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_runtime():
    if git_output("rev-parse", "HEAD") != PIN or git_output("diff", "--name-only", "HEAD"):
        raise ValueError("Starter kit phải ở đúng commit và file tracked phải khớp HEAD.")
    if platform.python_version() != "3.12.13":
        raise ValueError("Dùng Python 3.12.13 đã khôi phục ở R0.1.")


def resolve_policy(policy_id):
    if policy_id == "pid_water":
        return {"key": "pid_water", "config": None}
    if policy_id == "hybrid_p5_selected":
        return {"key": "hybrid", "config": yaml.safe_load(P5.read_text(encoding="utf-8"))["controller"]}
    if policy_id in PI_IDS:
        path = CONFIG_DIR / f"{policy_id}-v1.yaml"
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        if payload["policy_id"] != policy_id:
            raise ValueError(f"ID cấu hình không đúng tại {path}.")
        return {"key": policy_id, "config": payload["config"], "entrypoint": "pi"}
    raise ValueError(f"Controller chưa đăng ký: {policy_id}")


def input_hashes(policies, scenarios, scenario_root, schema_version):
    source = Path(__file__).resolve()
    split = SPLIT if schema_version == 2 else CONFIG_DIR / "splits-v1.yaml"
    paths = {
        source, WRAPPER, Path(__file__).with_name("run_hybrid.py").resolve(),
        split, STARTER / "uv.lock", STARTER / "score_leaderboard.py",
        STARTER / "smart_buildings/evaluate.py",
    }
    if schema_version == 2:
        paths.add(SPLIT.with_suffix(".sha256"))
    if PI_IDS.intersection(policies):
        paths.update({PI_ENTRYPOINT, PI_ENTRYPOINT.with_name("reference_zone_pi.py"),
                      PI_ENTRYPOINT.with_name("zone_pi_offhours.py")})
        paths.update(CONFIG_DIR / f"{policy_id}-v1.yaml" for policy_id in PI_IDS.intersection(policies))
    if "hybrid_p5_selected" in policies:
        paths.add(P5)
        paths.update(STARTER / "smart_buildings/baselines" / name for name in ("hybrid_policy.py", "policy_features.py"))
    for scenario in scenarios:
        config = scenario_root / scenario / "config.gin"
        paths.add(config)
        for relative in re.findall(r"""['"]([^'"]+\.(?:npy|csv))['"]""", config.read_text(encoding="utf-8")):
            paths.add((STARTER / relative).resolve())
    return {
        path.as_posix(): sha256(LEGACY_SOURCE if schema_version == 1 and path == source else path)
        for path in sorted(paths)
    }


def build_manifest(run_id, task, kind, steps, policies, scenarios, scenario_root, schema_version=2):
    check_runtime()
    if schema_version not in (1, 2) or (schema_version == 1 and PI_IDS.intersection(policies)):
        raise ValueError("Phiên bản manifest không tương thích với controller.")
    if kind not in ("smoke", "scored") or (kind == "scored" and steps != FULL_STEPS) or not 0 < steps <= FULL_STEPS:
        raise ValueError("Lượt chấm điểm phải đủ 8.640 bước.")
    for ids, pattern in (
        (scenarios, r"building_[a-zA-Z0-9_]+/[a-zA-Z0-9_]+"),
        (policies, r"[a-zA-Z0-9_]+"),
    ):
        if not ids or len(ids) != len(set(ids)) or any(not re.fullmatch(pattern, x) for x in ids):
            raise ValueError(f"Danh sách có ID sai hoặc trùng: {ids}")
    return {
        "schema_version": schema_version, "run_id": run_id, "task": task, "kind": kind, "steps": steps,
        "starter_kit_commit": PIN, "python": platform.python_version(), "default_workers": 2,
        "scenario_root": scenario_root.as_posix(),
        "policies": {key: resolve_policy(key) for key in policies},
        "scenarios": scenarios,
        "source_sha256": input_hashes(policies, scenarios, scenario_root, schema_version),
    }


@contextlib.contextmanager
def run_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def artifact_hashes(folder):
    return {name: sha256(folder / name) for name in ARTIFACTS}


def reusable(record, run_dir, manifest_hash, policy_id, scenario, key, steps):
    if (
        record.get("status") != "validated" or record.get("manifest_sha256") != manifest_hash
        or record.get("policy_id") != policy_id or record.get("scenario") != scenario
    ):
        return False
    try:
        folder = run_dir / record["output_dir"]
        summary, errors = validate_episode(folder, key, steps)
        if errors or summary is None or artifact_hashes(folder) != record["artifact_sha256"]:
            return False
        if policy_id in PI_IDS:
            telemetry = run_dir / record["attempt"] / "action_telemetry.json"
            if sha256(telemetry) != record["action_telemetry_sha256"]:
                return False
        return True
    except (OSError, KeyError, TypeError):
        return False


def episode(run_dir, manifest, manifest_hash, policy_id, scenario):
    building, weather = scenario.split("/")
    policy = manifest["policies"][policy_id]
    key, steps = policy["key"], manifest["steps"]
    entry = run_dir / "runs" / policy_id / f"{building}__{weather}"
    status_path = entry / "status.json"
    if status_path.exists():
        try:
            record = read_json(status_path)
        except (OSError, ValueError):
            record = {}
        if reusable(record, run_dir, manifest_hash, policy_id, scenario, key, steps):
            return record
    attempt = entry / "attempts" / uuid.uuid4().hex
    attempt.mkdir(parents=True)
    results = attempt / "results"
    telemetry = attempt / "action_telemetry.json"
    wrapper_args = [str(WRAPPER)]
    if policy.get("entrypoint") == "pi":
        config = attempt / "policy_config.json"
        atomic_json(config, policy["config"])
        wrapper_args = [
            str(PI_ENTRYPOINT), "--policy-id", policy_id, "--policy-config", str(config),
            "--telemetry-out", str(telemetry),
        ]
    command = [
        sys.executable, *wrapper_args, "--policies", key, "--scenarios-dir", manifest["scenario_root"],
        "--results-dir", str(results), "--buildings", building, "--weathers", weather, "--steps", str(steps),
    ]
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}
    env.pop("SMART_BUILDINGS_HYBRID_CONFIG", None)
    if policy["config"] is not None and policy.get("entrypoint") is None:
        env["SMART_BUILDINGS_HYBRID_CONFIG"] = json.dumps(policy["config"])
    base = {
        "policy_id": policy_id, "scenario": scenario, "manifest_sha256": manifest_hash, "steps": steps,
        "attempt": str(attempt.relative_to(run_dir)),
    }
    events = run_dir / "events.jsonl"
    append_event(events, {**base, "event": "started", "time": utc_now(), "command": command})
    print(f"Bắt đầu {policy_id} / {scenario}, {steps} bước.", flush=True)
    start = time.monotonic()
    folder = results / building / weather / key
    with (attempt / "evaluator.log").open("w", encoding="utf-8") as log:
        process = subprocess.run(command, cwd=STARTER, env=env, stdout=log, stderr=subprocess.STDOUT)
    summary, errors = validate_episode(folder, key, steps)
    telemetry_hash = None
    if policy.get("entrypoint") == "pi":
        try:
            actions = read_json(telemetry)
            if actions["steps"] != steps or not actions["groups"]:
                raise ValueError("sai số bước hoặc thiếu nhóm actuator")
            if policy_id == "zone_pi_offhours" and sum(actions["rule_counts"].values()) != steps:
                raise ValueError("thiếu lý do điều khiển ngoài giờ")
            telemetry_hash = sha256(telemetry)
        except (OSError, ValueError, KeyError) as exc:
            errors.append(f"Telemetry thiếu hoặc lỗi: {exc}")
    record = {
        **base, "status": "failed", "errors": errors, "exit_code": process.returncode,
        "wall_seconds": round(time.monotonic() - start, 3),
    }
    if process.returncode == 0 and summary is not None and not errors:
        record.update(
            status="validated", total_reward=summary["total_reward"],
            output_dir=str(folder.relative_to(run_dir)), artifact_sha256=artifact_hashes(folder),
            components={k: v for k, v in summary.items() if k.startswith("total_normalized_")},
        )
        if telemetry_hash is not None:
            record["action_telemetry_sha256"] = telemetry_hash
    atomic_json(status_path, record)
    append_event(events, {**record, "event": record["status"], "time": utc_now()})
    print(f"{record['status']} {policy_id} / {scenario}, {record['wall_seconds']} giây.", flush=True)
    return record


def aggregate(manifest, records):
    expected = {(p, s) for p in manifest["policies"] for s in manifest["scenarios"]}
    actual = {(r["policy_id"], r["scenario"]) for r in records if r["status"] == "validated"}
    if expected != actual or len(records) != len(expected):
        raise ValueError("Thiếu lượt hợp lệ hoặc trùng lượt. Xem events.jsonl.")
    if manifest["kind"] == "smoke":
        return {"kind": "smoke", "validated_count": len(records), "episodes": records}
    metrics = {}
    for policy in manifest["policies"]:
        rows = [r for r in records if r["policy_id"] == policy]
        scores = {r["scenario"]: abs(r["total_reward"] / FULL_STEPS) for r in rows}
        values = list(scores.values())
        metrics[policy] = {
            "mean": float(np.mean(values)), "p90": float(np.quantile(values, .90)),
            "worst": max(values), "per_scenario": scores,
        }
    return {"kind": "scored", "validated_count": len(records), "metrics": metrics, "episodes": records}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--task")
    parser.add_argument("--kind", choices=("smoke", "scored"), default="scored")
    parser.add_argument("--steps", type=int, default=FULL_STEPS)
    parser.add_argument("--policy-set")
    parser.add_argument("--scenario", action="append")
    parser.add_argument("--scenario-root", type=Path, default=SCENARIOS)
    parser.add_argument("--workers", type=int, default=2, choices=(1, 2))
    args = parser.parse_args()
    manifest_path = args.manifest.resolve()
    run_dir = manifest_path.parent
    with run_lock(run_dir / "run.lock"):
        if args.prepare:
            if manifest_path.exists() or not (args.task and args.policy_set and args.scenario):
                parser.error("Cần manifest mới, --task, --policy-set và --scenario.")
            manifest = build_manifest(
                run_dir.name, args.task, args.kind, args.steps, args.policy_set.split(","),
                args.scenario, args.scenario_root.resolve(),
            )
            atomic_json(manifest_path, manifest)
        else:
            manifest = read_json(manifest_path)
            current = build_manifest(
                run_dir.name, manifest["task"], manifest["kind"], manifest["steps"],
                list(manifest["policies"]), manifest["scenarios"], Path(manifest["scenario_root"]),
                manifest["schema_version"],
            )
            if manifest != current:
                raise ValueError("Nguồn hoặc cấu hình khác manifest đã khóa.")
            manifest_hash = sha256(manifest_path)
            with ThreadPoolExecutor(args.workers) as pool:
                futures = [
                    pool.submit(episode, run_dir, manifest, manifest_hash, policy, scenario)
                    for scenario in manifest["scenarios"] for policy in manifest["policies"]
                ]
                report = aggregate(manifest, [f.result() for f in futures])
            atomic_json(run_dir / "results.json", report)
            print(f"Đã kiểm {report['validated_count']} lượt.")


if __name__ == "__main__":
    main()
