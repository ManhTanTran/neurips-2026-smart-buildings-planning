"""Thu thập transition HVAC có đủ observation/action từ simulator chính thức."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import yaml

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
sys.path.insert(0, str(STARTER))

from smart_buildings import evaluate  # noqa: E402
from smart_buildings.baselines.hybrid_policy import (  # noqa: E402
    HybridControllerConfig,
    HybridHVACPolicy,
)
from smart_buildings.smart_control.utils.scenario_generator import (  # noqa: E402
    SimulationTracker,
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(temporary, path)


def load_policy(policy_key: str, metadata: dict[str, Any], action_spec: Any) -> Any:
    if policy_key == "hybrid_p5_selected":
        selected = yaml.safe_load(
            (ROOT / "configs/controllers/hybrid-p5-v1-selected.yaml").read_text(
                encoding="utf-8"
            )
        )
        config = HybridControllerConfig(**selected["controller"])
        return HybridHVACPolicy(metadata, action_spec, config=config)
    if policy_key == "pid_water":
        return evaluate.initialize_policy(
            evaluate.POLICY_MAP["pid_water"], metadata, action_spec
        )
    raise ValueError(f"Policy không được phép trong collector: {policy_key}")


def collect(building: str, weather: str, policy_key: str, steps: int, output: Path) -> None:
    scenario = STARTER / "smart_buildings/training_scenarios" / building / weather
    config_path = scenario / "config.gin"
    if not config_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy scenario config: {config_path}")

    env = evaluate.load_hybrid_environment(config_path)
    env.metrics_path = None
    env._occupancy_normalization_constant = 125.0
    tracker = SimulationTracker(env, vmin=280, vmax=310, capture_snapshots=False)
    metadata = evaluate.create_building_meta_data(env, scenario)
    action_spec = env.action_spec()
    policy = load_policy(policy_key, metadata, action_spec)

    obs_rows: list[np.ndarray] = []
    continuous_rows: list[np.ndarray] = []
    discrete_rows: list[np.ndarray] = []
    rewards: list[float] = []

    tracker.reset()
    obs = np.asarray(tracker.last_obs, dtype=np.float32)
    obs_rows.append(obs.copy())
    continuous_space = action_spec["continuous_action"]
    discrete_space = action_spec["discrete_action"]
    expected_obs_shape = obs.shape

    for step_index in range(steps):
        raw_action = evaluate.get_policy_action(policy, obs)
        action = evaluate.validate_action(raw_action, action_spec)
        continuous = action["continuous_action"]
        discrete = action["discrete_action"]
        if not np.all(np.isfinite(continuous)) or not np.all(np.isfinite(discrete)):
            raise ValueError(f"Action không hữu hạn tại bước {step_index}")
        if np.any(continuous < continuous_space.low) or np.any(
            continuous > continuous_space.high
        ):
            raise ValueError(f"Action liên tục vượt bounds tại bước {step_index}")
        if np.any(discrete < discrete_space.low) or np.any(discrete > discrete_space.high):
            raise ValueError(f"Action rời rạc vượt bounds tại bước {step_index}")

        continuous_rows.append(continuous.copy())
        discrete_rows.append(discrete.copy())
        obs_next, reward, terminated, truncated, _ = tracker.step(action)
        obs = np.asarray(obs_next, dtype=np.float32)
        if obs.shape != expected_obs_shape or not np.all(np.isfinite(obs)):
            raise ValueError(f"Observation sai shape/giá trị tại bước {step_index}")
        obs_rows.append(obs.copy())
        rewards.append(float(reward))
        if terminated or truncated:
            if step_index + 1 != steps:
                raise RuntimeError(
                    f"Episode kết thúc sớm ở bước {step_index + 1}/{steps}"
                )

    if len(rewards) != steps or len(obs_rows) != steps + 1:
        raise RuntimeError("Transition collector không tạo đúng số hàng.")

    arrays = {
        "obs": np.stack(obs_rows).astype(np.float32, copy=False),
        "continuous_action": np.stack(continuous_rows).astype(np.float32, copy=False),
        "discrete_action": np.stack(discrete_rows).astype(np.int32, copy=False),
        "reward": np.asarray(rewards, dtype=np.float32),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f"{output.stem}.{uuid.uuid4().hex}.tmp.npz")
    np.savez_compressed(temporary, **arrays)
    os.replace(temporary, output)

    meta_path = output.with_suffix(".json")
    starter_head = subprocess.run(
        ["git", "-C", str(STARTER), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    source_files = {
        "smart_buildings/evaluate.py": STARTER / "smart_buildings/evaluate.py",
        "smart_buildings/baselines/hybrid_policy.py": STARTER
        / "smart_buildings/baselines/hybrid_policy.py",
        "smart_buildings/baselines/policy_features.py": STARTER
        / "smart_buildings/baselines/policy_features.py",
        f"smart_buildings/training_scenarios/{building}/{weather}/config.gin": config_path,
    }
    meta = {
        "scenario": f"{building}/{weather}",
        "building": building,
        "weather": weather,
        "policy": policy_key,
        "steps": steps,
        "observation_shape": list(arrays["obs"].shape),
        "continuous_action_shape": list(arrays["continuous_action"].shape),
        "discrete_action_shape": list(arrays["discrete_action"].shape),
        "feature_names": list(metadata["observation_field_names"]),
        "zone_count": len(metadata["zone_temp_indices"]),
        "ahu_count": len(metadata["ahu_zone_assignments"]),
        "ahu_zone_assignments": metadata["ahu_zone_assignments"],
        "action_indices": {
            name: metadata[name]
            for name in (
                "temp_indices",
                "pressure_indices",
                "water_indices",
                "recirculation_indices",
                "zone_action_indices",
            )
        },
        "normalization": metadata["observation_normalization_metadata"],
        "starter_kit_commit": starter_head,
        "source_sha256": {
            name: sha256(path) for name, path in source_files.items() if path.is_file()
        },
        "dataset_sha256": sha256(output),
        "total_reward": float(np.sum(arrays["reward"], dtype=np.float64)),
    }
    atomic_json(meta_path, meta)
    print(
        f"Đã thu {building}/{weather} bằng {policy_key}: {steps:,} bước, "
        f"{meta['zone_count']} zone, reward={meta['total_reward']:.4f}; "
        f"lưu {output.relative_to(ROOT)}",
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Thu transition HVAC từ simulator.")
    parser.add_argument("--building", required=True)
    parser.add_argument("--weather", required=True)
    parser.add_argument(
        "--policy", required=True, choices=("hybrid_p5_selected", "pid_water")
    )
    parser.add_argument("--steps", type=int, default=8640)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    collect(args.building, args.weather, args.policy, args.steps, args.output.resolve())


if __name__ == "__main__":
    main()
