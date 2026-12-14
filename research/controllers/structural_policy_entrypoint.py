"""Đăng ký một recipe cố định với official evaluator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from smart_buildings import evaluate

from iteration2_policy_entrypoint import CommandTelemetry
from iteration2_policy_factory import checked_action, policy_type
from run_hybrid import ROOT, atomic_json

sys.path.append(str(ROOT / "research/rl"))

COUNTERS = (
    "mixed_step_count", "extra_hws_step_count", "damper_fallback_count",
    "damper_adjusted_ahu_steps", "precondition_step_count", "precondition_reason_counts", "trend_active_steps",
    "setback_reason_counts", "occupancy_unavailable_steps", "reset_counts",
    "reset_maximum_valve", "reset_maximum_shortfall_k",
)
SHORT_REVERSAL_STEPS = 3


class AHUCycling:
    """Đếm lần đảo trạng thái AHU trong ba bước sau lần đổi trước."""

    def __init__(self, ahu_count):
        self.ahu_count = ahu_count
        self.previous = None
        self.last_switch = np.zeros(ahu_count, dtype=int)
        self.short_reversals = 0

    def observe(self, discrete, step):
        states = discrete[:self.ahu_count]
        if self.previous is not None:
            changed = states != self.previous
            self.short_reversals += int(np.count_nonzero(
                changed & (self.last_switch > 0) & (step - self.last_switch <= SHORT_REVERSAL_STEPS)
            ))
            self.last_switch[changed] = step
        self.previous = states.copy()


def wrap_policy(name, definition):
    parent = policy_type(name, definition)
    instances = []

    class InstrumentedPolicy(parent):
        def __init__(self, building_meta_data, action_spec):
            super().__init__(building_meta_data, action_spec)
            self.command_telemetry = CommandTelemetry(building_meta_data)
            self.ahu_cycling = AHUCycling(len(building_meta_data["temp_indices"]))
            self.command_spec = action_spec
            instances.append(self)

        @property
        def name(self):
            return name

        def get_action(self, observation):
            action = checked_action(super().get_action(observation), self.command_spec)
            self.command_telemetry.observe(action)
            self.ahu_cycling.observe(action["discrete_action"], self.command_telemetry.steps)
            return action

    return InstrumentedPolicy, instances


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--policy-id", required=True)
    parser.add_argument("--definition", required=True, type=Path)
    parser.add_argument("--telemetry-out", required=True, type=Path)
    args, official = parser.parse_known_args()
    recipe = json.loads(args.definition.read_text(encoding="utf-8"))
    controller, instances = wrap_policy(args.policy_id, recipe)
    evaluate.POLICY_MAP[args.policy_id] = controller
    evaluate.main(official)
    if len(instances) != 1:
        raise ValueError("Mỗi worker chỉ được xử lý một policy trên một ca.")
    instance = instances[0]
    counts = {name: getattr(instance, name) for name in COUNTERS if hasattr(instance, name)}
    counts.update(ahu_count=instance.ahu_cycling.ahu_count, ahu_short_reversals=instance.ahu_cycling.short_reversals)
    if hasattr(instance, "_ahu_aggregator"):
        counts["weighted_fallback_count"] = getattr(instance._ahu_aggregator, "weighted_fallback_count", 0)
    atomic_json(args.telemetry_out, {
        "steps": instance.command_telemetry.steps, "groups": instance.command_telemetry.stats,
        "structural_diagnostics": counts,
    })


if __name__ == "__main__":
    main()
