"""Dựng chính xác controller Hybrid kèm các ablation đã khóa."""

from __future__ import annotations

from copy import deepcopy
import re

from smart_buildings.baselines.hybrid_policy import HybridControllerConfig, HybridHVACPolicy

from adaptive_damper_hybrid import AdaptiveDamperHybridPolicy
from bounded_trend_hybrid import BoundedTrendMixin
from mixed_demand_hybrid import MixedDemandHybridPolicy
from offhours_setback_hybrid import OffhoursSetbackMixin
from reset_hvac_actions import AIR, HWS, SAT, HVACActionResetMixin
from schedule_precondition_hybrid import SchedulePreconditionMixin
from tail_aware_ahu import METHODS, TailAwareHybridPolicy
from zone_demand_hybrid import ZoneDemandHybridPolicy

R3_BUILDERS = {
    "zone_p_only": ZoneDemandHybridPolicy,
    "zone_pi_antiwindup": ZoneDemandHybridPolicy,
    "tail_ahu": TailAwareHybridPolicy,
    "mixed_demand_coord": MixedDemandHybridPolicy,
    "adaptive_damper": AdaptiveDamperHybridPolicy,
}
R4_MIXINS = {
    "schedule_precondition": SchedulePreconditionMixin,
    "offhours_setback": OffhoursSetbackMixin,
    "bounded_trend_rule": BoundedTrendMixin,
}
R5_COMPONENTS = (SAT, AIR, HWS)

R3_KWARGS = {
    "zone_p_only": (set(), {}),
    "zone_pi_antiwindup": ({"ki_per_step"}, {"ki_per_step": .04}),
    "tail_ahu": ({"method"}, {}),
    "mixed_demand_coord": ({"heating_threshold_k"}, {"heating_threshold_k": .50}),
    "adaptive_damper": ({"min_retained_fraction"}, {"min_retained_fraction": .15}),
}


def make_hybrid_factory(recipe, *, name):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("ID controller không hợp lệ.")
    if set(recipe) - {"base", "r3", "r4", "r5"}:
        raise ValueError("Recipe chứa trường không có trong schema.")
    config = HybridControllerConfig(**deepcopy(recipe["base"]))
    policy_type = HybridHVACPolicy
    kwargs = {}
    r3 = recipe.get("r3")
    if r3 is not None:
        if set(r3) != {"kind", "parameters"} or r3["kind"] not in R3_BUILDERS:
            raise ValueError("Ablation R3 chưa được đăng ký.")
        key = r3["kind"]
        allowed, defaults = R3_KWARGS[key]
        if not set(r3["parameters"]) <= allowed:
            raise ValueError(f"Tham số ngoài schema R3: {key}")
        options = {**defaults, **r3["parameters"]}
        if key == "tail_ahu" and options.get("method") not in METHODS:
            raise ValueError("Cần khóa phương pháp tổng hợp AHU.")
        policy_type = R3_BUILDERS[key]
        kwargs.update(options)
    r4 = recipe.get("r4")
    if r4 is not None:
        if set(r4) != {"kind", "parameters"} or r4["kind"] not in R4_MIXINS:
            raise ValueError("Ablation R4 chưa được đăng ký.")
        key = r4["kind"]
        allowed = {"eco_margin_k"} if key == "offhours_setback" else set()
        if not set(r4["parameters"]) <= allowed:
            raise ValueError(f"Tham số ngoài schema R4: {key}")
        policy_type = type(f"R4_{key}", (R4_MIXINS[key], policy_type), {})
        kwargs.update(r4["parameters"])
    r5 = recipe.get("r5")
    if r5 is not None:
        enabled = tuple(r5)
        if not enabled or len(enabled) != len(set(enabled)) or not set(enabled) <= set(R5_COMPONENTS):
            raise ValueError("Recipe R5 có component sai hoặc bị lặp.")
        policy_type = type("R5ActionReset", (HVACActionResetMixin, policy_type), {})
        kwargs["reset_components"] = tuple(key for key in R5_COMPONENTS if key in enabled)

    class StructuralPolicy(policy_type):
        def __init__(self, building_meta_data, action_spec):
            super().__init__(building_meta_data, action_spec, config=config, **kwargs)

        @property
        def name(self):
            return name

    return StructuralPolicy
