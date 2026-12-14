"""Runner ablation R3–R5, với manifest và kết quả từng attempt."""

from __future__ import annotations

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
import os
import re
import subprocess
import sys
import time
from uuid import uuid4

import yaml

from evaluate_iteration2 import (
    FULL_STEPS, PIN, ROOT, SCENARIOS, SPLIT, STARTER, aggregate, artifact_hashes,
    check_runtime, read_json, reusable, run_lock, sha256,
)
from run_hybrid import append_event, atomic_json, utc_now, validate_episode

HERE = Path(__file__).resolve().parent
ENTRYPOINT = HERE / "structural_policy_entrypoint.py"
GENERATED = ROOT / "experiments/research-iteration-2/scenario-preflight-v1"
D5 = ROOT / "configs/research_iteration_2/d5-final.yaml"

SOURCES = (
    "evaluate_structural_iteration2.py", "structural_policy_entrypoint.py",
    "structural_policy_recipe.py", "iteration2_policy_entrypoint.py", "iteration2_policy_factory.py",
    "evaluate_iteration2.py", "run_hybrid.py", "tail_aware_ahu.py",
    "mixed_demand_hybrid.py", "adaptive_damper_hybrid.py", "zone_demand_hybrid.py",
    "bounded_trend_hybrid.py", "schedule_precondition_hybrid.py",
    "offhours_setback_hybrid.py", "reset_hvac_actions.py",
    "reference_zone_pi.py", "zone_pi_offhours.py", "zone_demand_pid.py", "mixed_demand_pid.py",
    "adaptive_damper_pid.py", "schedule_precondition_pid.py", "offhours_setback_pid.py", "bounded_trend_pid.py",
    "reset_hvac_pid.py",
)


def verify_checksum(path):
    value = sha256(path)
    if value != path.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError(f"Checksum không khớp cho {path}.")
    return value


def scenario_inventory(group, kind, custom_pairs):
    split_hash = verify_checksum(SPLIT)
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
    if group == "D0":
        expected = split["historical_pairs"]["D0"]
        directory = SCENARIOS
        source = None
    elif group in {"D2", "D3", "D4", "D5"}:
        expected = split["splits"][group]["pairs"]
        source = GENERATED / f"scenario_receipt_{group.lower()}_pairs.json"
        directory = GENERATED / "scenarios"
        if group == "D5":
            if kind != "scored":
                raise ValueError("D5 chỉ dùng cho đánh giá cuối.")
            verify_checksum(D5)
            saved = yaml.safe_load(D5.read_text(encoding="utf-8"))
            if saved["split_sha256"] != split_hash or saved["pairs"] != expected:
                raise ValueError("Manifest D5 khác split đang dùng.")
    else:
        raise ValueError(f"Group chưa được hỗ trợ: {group}")
    pairs = expected if custom_pairs is None else custom_pairs
    if kind == "scored" and pairs != expected:
        raise ValueError("Lượt chấm phải dùng toàn bộ group đã khóa.")
    if not pairs or len(set(pairs)) != len(pairs) or not set(pairs) <= set(expected):
        raise ValueError("Cặp kịch bản sai hoặc trùng.")
    if source is not None:
        receipt = read_json(source)
        if receipt["group"] != group or receipt["split_sha256"] != split_hash:
            raise ValueError("Receipt sai group hoặc khác split.")
        if group == "D5" and receipt["scenarios"] != saved["scenario_artifacts"]:
            raise ValueError("Receipt D5 không đúng bản final đã khóa.")
        for pair in pairs:
            current = receipt["scenarios"][pair]
            if set(current) != {"config.gin", "floor_plan.npy", "zone_map.npy"}:
                raise ValueError(f"Receipt thiếu file tại {pair}.")
            if any(sha256(directory / pair / name) != value for name, value in current.items()):
                raise ValueError(f"File kịch bản đã đổi: {pair}")
    return pairs, directory, source


def make_manifest(run_id, study):
    check_runtime()
    kind, steps = study["kind"], study["steps"]
    if kind not in {"smoke", "scored"} or not 1 <= steps <= FULL_STEPS or (kind == "scored" and steps != FULL_STEPS):
        raise ValueError("Horizon phải khớp loại lượt smoke hoặc scored.")
    policies = study["policies"]
    if not policies or any(not re.fullmatch(r"[A-Za-z0-9_-]+", name) for name in policies):
        raise ValueError("Manifest có ID policy không hợp lệ.")
    from structural_policy_entrypoint import policy_type
    for name, definition in policies.items():
        policy_type(name, definition)
    group = study["group"]
    if group == "D5" and (study["task"] != "R8.2" or not 1 <= len(policies) <= 2):
        raise ValueError("D5 chỉ nhận incumbent và tối đa một finalist theo ngân sách 60 lượt.")
    pairs, directory, receipt = scenario_inventory(group, kind, study.get("pairs"))
    source_files = {
        *(HERE / filename for filename in SOURCES),
        SPLIT, SPLIT.with_suffix(".sha256"), STARTER / "uv.lock", STARTER / "score_leaderboard.py",
        STARTER / "smart_buildings/evaluate.py",
        *(STARTER / "smart_buildings/baselines" / name for name in (
            "hybrid_policy.py", "policy_features.py", "pid.py", "pid_plus.py",
        )),
    }
    if receipt is not None:
        source_files.add(receipt)
    for definition in policies.values():
        if definition["family"] == "residual":
            source_files.update({Path(definition["weights"]), ROOT / "research/rl/residual_env.py",
                                 ROOT / "research/rl/residual_policy.py"})
    if group == "D5":
        source_files.update((D5, D5.with_suffix(".sha256")))
    for pair in pairs:
        config = directory / pair / "config.gin"
        source_files.add(config)
        source_files.update(
            (STARTER / name).resolve()
            for name in re.findall(r"""['"]([^'"]+\.(?:npy|csv))['"]""", config.read_text(encoding="utf-8"))
        )
    return {
        "schema_version": 1, "run_id": run_id, "task": study["task"], "kind": kind,
        "steps": steps, "group": group, "starter_kit_commit": PIN,
        "scenario_root": directory.as_posix(), "scenarios": pairs, "policies": policies, "study": study,
        "source_sha256": {str(path): sha256(path) for path in sorted(source_files)},
    }


def run_case(run, manifest, manifest_hash, name, pair):
    entry = run / "runs" / name / pair.replace("/", "__")
    status = entry / "status.json"
    steps = manifest["steps"]
    if status.exists():
        row = read_json(status)
        if reusable(row, run, manifest_hash, name, pair, name, steps):
            telemetry = run / row["attempt"] / "action_telemetry.json"
            if telemetry.exists() and sha256(telemetry) == row["action_telemetry_sha256"]:
                return row
    attempt = entry / "attempts" / uuid4().hex
    attempt.mkdir(parents=True)
    definition, telemetry = attempt / "definition.json", attempt / "action_telemetry.json"
    atomic_json(definition, manifest["policies"][name])
    building, weather = pair.split("/")
    command = [
        sys.executable, str(ENTRYPOINT), "--policy-id", name, "--definition", str(definition),
        "--telemetry-out", str(telemetry), "--policies", name,
        "--scenarios-dir", manifest["scenario_root"], "--results-dir", str(attempt / "results"),
        "--buildings", building, "--weathers", weather, "--steps", str(steps),
    ]
    common = {
        "policy_id": name, "scenario": pair, "manifest_sha256": manifest_hash, "steps": steps,
        "attempt": str(attempt.relative_to(run)),
    }
    events = run / "events.jsonl"
    append_event(events, {**common, "event": "started", "time": utc_now(), "command": command})
    print(f"Bắt đầu {name} / {pair}, {steps} bước.", flush=True)
    start = time.monotonic()
    with (attempt / "evaluator.log").open("w", encoding="utf-8") as log:
        process = subprocess.run(command, cwd=STARTER, env={**os.environ, "PYTHONUTF8": "1"}, stdout=log, stderr=subprocess.STDOUT)
    output = attempt / "results" / pair / name
    summary, errors = validate_episode(output, name, steps)
    try:
        payload = read_json(telemetry)
        if payload["steps"] != steps or not payload["groups"]:
            raise ValueError("Telemetry thiếu số bước hoặc nhóm actuator.")
    except (OSError, ValueError, KeyError) as exc:
        errors.append(str(exc))
    passed = process.returncode == 0 and summary is not None and not errors
    row = {
        **common, "status": "validated" if passed else "failed", "errors": errors,
        "exit_code": process.returncode, "wall_seconds": round(time.monotonic() - start, 3),
    }
    if passed:
        row.update(
            total_reward=summary["total_reward"], output_dir=str(output.relative_to(run)),
            artifact_sha256=artifact_hashes(output), action_telemetry_sha256=sha256(telemetry),
            diagnostics=payload["structural_diagnostics"],
            components={k: v for k, v in summary.items() if k.startswith("total_normalized_")},
        )
    atomic_json(status, row)
    append_event(events, {**row, "event": row["status"], "time": utc_now()})
    if not passed:
        raise RuntimeError(f"Lượt {name}/{pair} không hợp lệ; xem {attempt / 'evaluator.log'}.")
    return row


def execute(run, manifest, manifest_hash, workers):
    remaining = iter((name, pair) for pair in manifest["scenarios"] for name in manifest["policies"])
    records = []
    with ThreadPoolExecutor(workers) as pool:
        pending = {pool.submit(run_case, run, manifest, manifest_hash, *next(remaining)) for _ in range(
            min(workers, len(manifest["scenarios"]) * len(manifest["policies"]))
        )}
        while pending:
            ready, pending = wait(pending, return_when=FIRST_COMPLETED)
            records.extend(f.result() for f in ready)
            for _ in ready:
                item = next(remaining, None)
                if item is not None:
                    pending.add(pool.submit(run_case, run, manifest, manifest_hash, *item))
    records.sort(key=lambda row: (row["scenario"], row["policy_id"]))
    return aggregate(manifest, records)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    path = args.manifest.resolve()
    run = path.parent
    with run_lock(run / "run.lock"):
        if args.study is not None:
            if path.exists():
                raise FileExistsError(f"Manifest đã khóa: {path}")
            study = yaml.safe_load(args.study.read_text(encoding="utf-8"))
            atomic_json(path, make_manifest(run.name, study))
            print(f"Đã khóa manifest structural: {path}")
            return
        manifest = read_json(path)
        if manifest != make_manifest(run.name, manifest["study"]):
            raise ValueError("Source, dữ liệu hoặc study đã sai checksum.")
        result = execute(run, manifest, sha256(path), args.workers)
        atomic_json(run / "results.json", result)
        print(f"Đã kiểm {result['validated_count']} lượt {manifest['group']}.")


if __name__ == "__main__":
    main()
