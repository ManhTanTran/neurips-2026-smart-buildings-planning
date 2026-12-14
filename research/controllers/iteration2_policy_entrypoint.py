"""Đăng ký controller Iteration 2 và gọi evaluator chính thức."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
from smart_buildings import evaluate

from reference_zone_pi import ReferenceZonePIPolicy, ZonePIConfig
from run_hybrid import atomic_json
from zone_pi_offhours import ZonePIOffhoursPolicy


class CommandTelemetry:
    """Ghi phạm vi và tỷ lệ sát biên của command theo nhóm actuator."""

    def __init__(self, metadata):
        self.groups = {
            family: np.asarray(metadata.get(key, ()), dtype=int)
            for family, key in (
                ("ahu_sat", "temp_indices"),
                ("pressure", "pressure_indices"),
                ("hot_water", "water_indices"),
                ("recirculation", "recirculation_indices"),
            )
        }
        for family, key in (
            ("zone_damper", "supply_air_damper_percentage_command"),
            ("zone_reheat", "reheat_valve_percentage_command"),
        ):
            self.groups[family] = np.asarray(
                [slots[key] for slots in metadata["zone_action_indices"].values() if key in slots],
                dtype=int,
            )
        self.groups = {family: indices for family, indices in self.groups.items() if indices.size}
        self.stats = {}
        self.steps = 0
        self.rule_counts = Counter()

    def observe(self, action):
        continuous = action["continuous_action"]
        self.steps += 1
        for family, indices in self.groups.items():
            values = continuous[indices]
            lo, hi = float(values.min()), float(values.max())
            row = self.stats.setdefault(family, {"samples": 0, "at_min": 0, "at_max": 0, "min": lo, "max": hi})
            row["samples"] += int(values.size)
            row["at_min"] += int(np.count_nonzero(values <= -0.999))
            row["at_max"] += int(np.count_nonzero(values >= 0.999))
            row["min"] = min(lo, row["min"])
            row["max"] = max(hi, row["max"])


def register_reference_pi(policy_id, config, telemetry):
    config = dict(config)
    if policy_id == "zone_pi_offhours":
        base = ZonePIOffhoursPolicy
        extra = {"eco_margin_k": config.pop("eco_margin_k")}
    elif policy_id == "reference_zone_pi":
        base, extra = ReferenceZonePIPolicy, {}
    else:
        raise ValueError(f"Controller chưa đăng ký: {policy_id}")
    gains = ZonePIConfig(**config)

    class InstrumentedReferencePI(base):
        def __init__(self, building_meta_data, action_spec):
            super().__init__(building_meta_data, action_spec, config=gains, **extra)
            self.command_log = CommandTelemetry(building_meta_data)
            telemetry.append(self.command_log)

        def get_action(self, obs):
            action = super().get_action(obs)
            self.command_log.observe(action)
            if policy_id == "zone_pi_offhours":
                self.command_log.rule_counts[self.last_rule] += 1
            return action

    evaluate.POLICY_MAP[policy_id] = InstrumentedReferencePI


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--policy-id", choices=("reference_zone_pi", "zone_pi_offhours"), required=True)
    parser.add_argument("--policy-config", type=Path, required=True)
    parser.add_argument("--telemetry-out", type=Path, required=True)
    args, evaluator_args = parser.parse_known_args()
    raw = json.loads(args.policy_config.read_text(encoding="utf-8"))
    telemetry = []
    register_reference_pi(args.policy_id, raw, telemetry)
    evaluate.main(evaluator_args)
    if len(telemetry) != 1 or telemetry[0].steps == 0:
        raise RuntimeError("Mỗi attempt phải có đúng một trace command có dữ liệu.")
    log = telemetry[0]
    atomic_json(args.telemetry_out, {"steps": log.steps, "groups": log.stats, "rule_counts": log.rule_counts})


if __name__ == "__main__":
    main()
