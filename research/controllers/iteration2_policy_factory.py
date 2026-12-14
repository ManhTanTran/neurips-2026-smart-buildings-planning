"""Dựng controller từ recipe, dùng chung cho evaluator và notebook."""

from hashlib import sha256
from pathlib import Path

import numpy as np
from smart_buildings.baselines.pid_plus import PIDWaterResetPolicy

from adaptive_damper_pid import make_pid_adaptive_damper
from bounded_trend_pid import make_pid_bounded_trend
from mixed_demand_pid import make_pid_mixed_demand
from offhours_setback_pid import make_pid_offhours_setback
from reference_zone_pi import ReferenceZonePIPolicy, ZonePIConfig
from reset_hvac_pid import make_pid_hvac_reset
from schedule_precondition_pid import make_pid_schedule_precondition
from structural_policy_recipe import make_hybrid_factory
from zone_demand_pid import make_pid_zone_demand
from zone_pi_offhours import ZonePIOffhoursPolicy

PID_RULES = {
    "pid_zone_demand": (make_pid_zone_demand, "ki_per_step"),
    "pid_mixed_demand": (make_pid_mixed_demand, "heating_threshold_k"),
    "pid_adaptive_damper": (make_pid_adaptive_damper, "min_retained_fraction"),
}
PID_SCHEDULE_RULES = {
    "pid_schedule_precondition": (make_pid_schedule_precondition, set()),
    "pid_offhours_setback": (make_pid_offhours_setback, {"eco_margin_k"}),
    "pid_bounded_trend_rule": (make_pid_bounded_trend, set()),
}

def policy_type(name, definition):
    family = definition["family"]
    if family == "residual":
        if set(definition) != {"family", "base", "weights", "weight_sha256"} or definition["base"]["family"] == "residual":
            raise ValueError("Recipe residual không hợp lệ.")
        path = Path(definition["weights"])
        if sha256(path.read_bytes()).hexdigest() != definition["weight_sha256"]:
            raise ValueError("Checkpoint residual không khớp checksum.")
        from residual_env import ResidualPolicy
        from residual_policy import ResidualActor, SharedResidualNetwork

        parent = policy_type(name, definition["base"])
        network = SharedResidualNetwork.load(path)

        class FrozenResidual:
            def __init__(self, meta, spec):
                actor = ResidualActor(meta, network)
                self.wrapped = ResidualPolicy(parent(meta, spec), spec, actor, limit=network.limit)

            def get_action(self, observation):
                return self.wrapped.get_action(observation)

        return FrozenResidual
    if family == "hybrid":
        return make_hybrid_factory(definition["recipe"], name=name)
    if family == "pid_hvac_reset":
        if set(definition) != {"family", "base", "components"} or definition["base"]["family"] not in {
            "pid_water", "reference_zone_pi", "zone_pi_offhours", *PID_RULES, *PID_SCHEDULE_RULES,
        }:
            raise ValueError("Reset HVAC cần controller nền thuộc họ PID Water.")
        return make_pid_hvac_reset(policy_type(name, definition["base"]), components=definition["components"])
    if family in PID_SCHEDULE_RULES:
        factory, parameters = PID_SCHEDULE_RULES[family]
        if set(definition) != {"family", "base", *parameters} or definition["base"]["family"] not in {
            "pid_water", "reference_zone_pi", "zone_pi_offhours", *PID_RULES,
        }:
            raise ValueError("Biến thể theo lịch cần controller nền thuộc họ PID Water.")
        return factory(policy_type(name, definition["base"]), **{key: definition[key] for key in parameters})
    if family in PID_RULES:
        factory, parameter = PID_RULES[family]
        if set(definition) != {"family", "base", parameter} or definition["base"]["family"] not in {
            "pid_water", "reference_zone_pi", "zone_pi_offhours",
        }:
            raise ValueError("Biến thể R3 cần controller nền thuộc họ PID Water.")
        return factory(policy_type(name, definition["base"]), **{parameter: definition[parameter]})
    if family == "pid_water":
        if set(definition) != {"family"}:
            raise ValueError("PID Water sử dụng cấu hình starter kit.")
        return PIDWaterResetPolicy
    if family not in {"reference_zone_pi", "zone_pi_offhours"}:
        raise ValueError(f"Family controller chưa đăng ký: {family}")
    config = dict(definition["config"])
    offhours = family == "zone_pi_offhours"
    margin = config.pop("eco_margin_k") if offhours else None
    gains = ZonePIConfig(**config)
    parent = ZonePIOffhoursPolicy if offhours else ReferenceZonePIPolicy

    class FrozenPI(parent):
        def __init__(self, meta, spec):
            options = {"eco_margin_k": margin} if offhours else {}
            super().__init__(meta, spec, config=gains, **options)

    return FrozenPI


def checked_action(action, spec):
    if set(action) != {"continuous_action", "discrete_action"}:
        raise ValueError("Controller trả sai nhóm action.")
    for key, value in action.items():
        x = np.asarray(value)
        box = spec[key]
        if x.shape != tuple(box.shape) or not np.isfinite(x).all() or np.any(x < box.low) or np.any(x > box.high):
            raise ValueError(f"Action không hợp lệ: {key}.")
        if key == "discrete_action" and np.any(x != np.rint(x)):
            raise ValueError("Action rời rạc không nguyên.")
    return action
