import numpy as np
import pytest
from gymnasium.spaces import Box
from smart_buildings.baselines.hybrid_policy_test import _fixture

from evaluate_structural_iteration2 import FULL_STEPS, make_manifest, scenario_inventory
from structural_policy_entrypoint import AHUCycling, checked_action, policy_type, wrap_policy


def test_structural_entrypoint_commands_are_checked_and_recorded():
    meta, spec, obs = _fixture((293, 296, 303))
    definition = {"family": "hybrid", "recipe": {
        "base": {"reheat_mode": "binary"}, "r3": {"kind": "tail_ahu", "parameters": {"method": "max"}},
    }}
    controller, instances = wrap_policy("r3_tail_max", definition)
    policy = controller(meta, spec)
    action = policy.get_action(obs)
    assert len(instances) == 1 and policy.name == "r3_tail_max"
    assert policy.command_telemetry.steps == 1
    assert policy.command_telemetry.stats["zone_damper"]["samples"] == 3
    action["continuous_action"][0] = np.nan
    with pytest.raises(ValueError, match="Action không hợp lệ"):
        checked_action(action, spec)


def test_structural_manifest_binds_frozen_subset_and_policy():
    pair = "building_train_8/atlanta_1"
    plan = {
        "kind": "smoke", "steps": 12, "task": "R3", "group": "D0",
        "policies": {"baseline": {"family": "pid_water"}}, "pairs": [pair],
    }
    manifest = make_manifest("smoke", plan)
    assert manifest["scenarios"] == [pair] and manifest["policies"] == plan["policies"]
    assert any("config.gin" in source for source in manifest["source_sha256"])
    assert any("structural_policy_recipe.py" in source for source in manifest["source_sha256"])
    with pytest.raises(ValueError, match="toàn bộ group"):
        make_manifest("wrong", {**plan, "kind": "scored", "steps": FULL_STEPS})
    with pytest.raises(ValueError, match="D5 chỉ"):
        scenario_inventory("D5", "smoke", None)


@pytest.mark.parametrize("family", ("pid_water", "reference_zone_pi", "zone_pi_offhours"))
def test_zone_demand_on_pid_family_keeps_ahu_and_water_actions(family):
    meta, spec, obs = _fixture((293.0, 295.0, 296.4))
    spec = {name: Box(low=space.low, high=space.high, dtype=space.low.dtype) for name, space in spec.items()}
    meta.update(comfort_temp_window=(294.0, 296.0), eco_temp_window=(294.0, 296.0))
    base = {"family": family}
    if family != "pid_water":
        base["config"] = {"kp": .5, "ki_per_step": .02, "integral_limit": 10.0}
    if family == "zone_pi_offhours":
        base["config"]["eco_margin_k"] = .25
    reference = policy_type("base", base)(meta, spec)
    policies = {
        gain: policy_type("candidate", {"family": "pid_zone_demand", "base": base, "ki_per_step": gain})(meta, spec)
        for gain in (0.0, .04)
    }
    original = reference.get_action(obs)
    for policy in policies.values():
        action = checked_action(policy.get_action(obs), spec)
        np.testing.assert_array_equal(action["continuous_action"][:5], original["continuous_action"][:5])
        np.testing.assert_array_equal(action["discrete_action"], original["discrete_action"])
        assert action["continuous_action"][8] == -1.0  # Không reheat zone trong band.
    proportional, integral = policies[0.0], policies[.04]
    assert proportional._zone_integrals["VAV_1"].heating == 0.0
    assert integral._zone_integrals["VAV_1"].heating > 0.0
    assert integral._zone_integrals["VAV_3"].cooling > 0.0
    integral.reset()
    assert integral._zone_integrals == {}


@pytest.mark.parametrize(("temperatures", "expect_boost"), [
    ((293.0, 304.0, 295.0), True), ((293.9, 304.0, 295.0), False),
    ((295.0, 304.0, 295.0), False), ((291.0, 295.0, 295.0), False),
])
def test_pid_mixed_demand_only_boosts_water_for_active_reheat(temperatures, expect_boost):
    meta, spec, obs = _fixture(temperatures)
    meta.update(comfort_temp_window=(294.0, 296.0), eco_temp_window=(294.0, 296.0))
    base = {"family": "pid_water"}
    recipe = {"family": "pid_mixed_demand", "base": base, "heating_threshold_k": .5}
    original = policy_type("base", base)(meta, spec).get_action(obs)
    candidate = policy_type("candidate", recipe)(meta, spec)
    action = checked_action(candidate.get_action(obs), spec)
    changed = set(np.flatnonzero(action["continuous_action"] != original["continuous_action"]))
    assert changed == ({3} if expect_boost else set())
    assert candidate.extra_hws_step_count == int(expect_boost)
    np.testing.assert_array_equal(action["discrete_action"], original["discrete_action"])
    if expect_boost:
        assert action["continuous_action"][3] > original["continuous_action"][3]
        assert action["continuous_action"][6] > -1  # Zone lạnh đã mở reheat từ policy nền.


@pytest.mark.parametrize("has_flow_proxy", (True, False))
def test_pid_adaptive_damper_preserves_weighted_command_and_central_hvac(has_flow_proxy):
    meta, spec, obs = _fixture((293.3, 297.5, 298.5))
    meta.update(comfort_temp_window=(294.0, 296.0), eco_temp_window=(294.0, 296.0))
    capacities = np.array([.3, .5, .4])
    if has_flow_proxy:
        meta["observation_field_names"].extend(f"VAV_{i}_supply_air_flowrate_setpoint" for i in range(1, 4))
        meta["observation_normalization_metadata"]["supply_air_flowrate_setpoint"] = {
            "sample_mean": .2, "sample_std": .1,
        }
        obs = np.append(obs, (capacities - .2) / .1)
    base = {"family": "pid_water"}
    recipe = {"family": "pid_adaptive_damper", "base": base, "min_retained_fraction": .15}
    original = policy_type("base", base)(meta, spec).get_action(obs)
    controller = policy_type("candidate", recipe)(meta, spec)
    action = checked_action(controller.get_action(obs), spec)
    np.testing.assert_array_equal(action["discrete_action"], original["discrete_action"])
    slots = [5, 7, 9]
    non_damper = sorted(set(range(11)) - set(slots))
    np.testing.assert_array_equal(action["continuous_action"][non_damper], original["continuous_action"][non_damper])
    before = (original["continuous_action"][slots] + 1.) * .5
    after = (action["continuous_action"][slots] + 1.) * .5
    if has_flow_proxy:
        assert after[1] > before[1]
        assert after[0] == pytest.approx(.15)
        assert np.dot(after, capacities) == pytest.approx(np.dot(before, capacities))
        assert controller.damper_adjusted_ahu_steps == 1
    else:
        np.testing.assert_array_equal(after, before)
        assert controller.damper_fallback_count == 1


@pytest.mark.parametrize(("temperature", "soon", "sign"), [(291., 1., 1), (300., 1., -1), (291., 0., 0), (300., None, 0)])
def test_pid_preconditions_only_in_announced_window(temperature, soon, sign):
    meta, spec, obs = _fixture((temperature,), comfort_mode_soon=soon or 0.0)
    meta.update(comfort_temp_window=(294.0, 297.0), eco_temp_window=(289.0, 301.0))
    if soon is None:
        index = meta["observation_field_names"].index("comfort_mode_soon")
        del meta["observation_field_names"][index]
        obs = np.delete(obs, index)
    base = {"family": "pid_zone_demand", "base": {"family": "pid_water"}, "ki_per_step": .04}
    recipe = {"family": "pid_schedule_precondition", "base": base}
    original = policy_type("base", base)(meta, spec).get_action(obs)
    candidate = policy_type("candidate", recipe)(meta, spec)
    action = checked_action(candidate.get_action(obs), spec)
    assert original["discrete_action"][0] == 0
    assert candidate.eco_temp_window == (289.0, 301.0)
    if sign:
        assert action["discrete_action"][0] == 1
        assert np.sign(action["continuous_action"][0]) == sign
        assert candidate.precondition_reason_counts == {"precondition": 1}
    else:
        for key in spec:
            np.testing.assert_array_equal(original[key], action[key])
        reason = "missing_schedule" if soon is None else "offhours"
        assert candidate.precondition_reason_counts == {reason: 1}
    candidate.reset()
    assert candidate.precondition_step_count == 0 and not candidate.precondition_reason_counts


@pytest.mark.parametrize("have_occupancy", (False, True))
def test_pid_setback_uses_runtime_schedule_and_eco_guard(have_occupancy):
    meta, spec, obs = _fixture((291.0,))
    meta.update(comfort_temp_window=(294.0, 297.0), eco_temp_window=(289.0, 301.0))
    names = meta["observation_field_names"]
    angle = 2 * np.pi * 10 / 24
    obs[names.index("hod_sin_000")], obs[names.index("hod_cos_000")] = np.sin(angle), np.cos(angle)
    if have_occupancy:
        names.append("num_occupants")
        obs = np.append(obs, 0.)
    base = {"family": "pid_water"}
    recipe = {"family": "pid_offhours_setback", "base": base, "eco_margin_k": .25}
    candidate = policy_type("setback", recipe)(meta, spec)
    assert policy_type("base", base)(meta, spec).get_action(obs)["discrete_action"][0] == 1
    action = checked_action(candidate.get_action(obs), spec)
    assert action["discrete_action"].tolist() == [0, 0]
    assert action["continuous_action"][2] == spec["continuous_action"].high[2]
    assert candidate.occupancy_unavailable_steps == int(not have_occupancy)
    obs[names.index("VAV_1_zone_air_temperature_sensor")] = (288.6 - 295.) / 5.
    assert checked_action(candidate.get_action(obs), spec)["discrete_action"][0] == 1
    obs[names.index("VAV_1_zone_air_temperature_sensor")] = (291. - 295.) / 5.
    obs[names.index("comfort_mode_soon")] = 1.
    assert checked_action(candidate.get_action(obs), spec)["discrete_action"][0] == 1
    assert candidate.setback_reason_counts == {"setback": 1, "eco_guard": 1, "comfort_soon": 1}


@pytest.mark.parametrize("soon", (0.0, 1.0))
def test_pid_bounded_trend_is_causal_and_zone_local(soon):
    meta, spec, before = _fixture((295.6, 295.2), comfort_mode_soon=soon)
    _, _, after = _fixture((295.94, 295.2), comfort_mode_soon=soon)
    meta.update(comfort_temp_window=(294.0, 296.0), eco_temp_window=(294.0, 296.0))
    base = {"family": "pid_water"}
    candidate = policy_type("trend", {"family": "pid_bounded_trend_rule", "base": base})(meta, spec)
    incumbent = policy_type("base", base)(meta, spec)
    candidate.get_action(before)
    incumbent.get_action(before)
    observation_copy = after.copy()
    action = checked_action(candidate.get_action(after), spec)
    baseline = incumbent.get_action(after)
    np.testing.assert_array_equal(observation_copy, after)
    assert candidate._filtered_slope["VAV_1"] > 0
    assert candidate._filtered_slope["VAV_2"] == 0
    assert (action["continuous_action"][5] > baseline["continuous_action"][5]) == bool(soon)
    assert candidate.trend_active_steps == int(soon)
    candidate.reset()
    candidate.get_action(after)
    assert candidate.trend_active_steps == 0


def test_ahu_cycling_counts_only_short_reversals_and_excludes_water_switch():
    tracker = AHUCycling(2)
    for step, states in enumerate([
        [0, 0, 0], [1, 0, 1], [1, 1, 0], [0, 1, 1], [0, 1, 0], [0, 1, 1], [0, 0, 0],
    ], start=1):
        tracker.observe(np.array(states), step)
    assert tracker.short_reversals == 1


@pytest.mark.parametrize(("temps", "outside", "changed"), [
    ((296.15, 296.3), 295.0, True), ((296.15, 296.3), 305.0, False),
    ((292.5, 292.8), 290.0, False), ((298.5, 299.0), 290.0, False),
])
def test_pid_sat_reset_only_adjusts_cooling_sat_with_headroom(temps, outside, changed):
    meta, spec, obs = _fixture(temps)
    meta.update(comfort_temp_window=(294., 296.), eco_temp_window=(294., 296.))
    obs[meta["observation_field_names"].index("ahs_ahu_1_outside_air_temperature_sensor")] = (outside - 295.) / 10.
    base = {"family": "pid_water"}
    recipe = {"family": "pid_hvac_reset", "base": base, "components": ["sat_reset"]}
    original = policy_type("base", base)(meta, spec).get_action(obs)
    candidate = policy_type("sat", recipe)(meta, spec)
    action = checked_action(candidate.get_action(obs), spec)
    np.testing.assert_array_equal(original["discrete_action"], action["discrete_action"])
    np.testing.assert_array_equal(original["continuous_action"][1:], action["continuous_action"][1:])
    assert (action["continuous_action"][0] > original["continuous_action"][0]) == changed
    assert candidate.reset_counts["sat_reset"] == int(changed)


@pytest.mark.parametrize(("component", "temps", "outside", "slot", "direction"), [
    ("airside_reset", (296.15, 296.3), 295., 1, -1),
    ("airside_reset", (296.15, 296.3), 305., 1, 0),
    ("airside_reset", (296.3, 297.9), 295., 1, 0),
    ("hws_reset", (292.45, 294.5), 295., 3, 1),
    ("hws_reset", (293.4, 294.5), 295., 3, 0),
    ("hws_reset", (296.5, 297.5), 295., 3, 0),
])
def test_pid_pressure_and_hws_resets_are_isolated(component, temps, outside, slot, direction):
    meta, spec, obs = _fixture(temps)
    meta.update(comfort_temp_window=(294., 296.), eco_temp_window=(294., 296.))
    obs[meta["observation_field_names"].index("ahs_ahu_1_outside_air_temperature_sensor")] = (outside - 295.) / 10.
    base = {"family": "pid_water"}
    recipe = {"family": "pid_hvac_reset", "base": base, "components": [component]}
    original = policy_type("base", base)(meta, spec).get_action(obs)
    policy = policy_type("reset", recipe)(meta, spec)
    action = checked_action(policy.get_action(obs), spec)
    np.testing.assert_array_equal(original["discrete_action"], action["discrete_action"])
    delta = action["continuous_action"] - original["continuous_action"]
    assert np.sign(delta[slot]) == direction
    assert not np.any(np.delete(delta, slot))
    assert policy.reset_counts[component] == int(bool(direction))
    if component == "hws_reset" and direction:
        assert policy.reset_maximum_valve >= .75 and policy.reset_maximum_shortfall_k >= 1.5
