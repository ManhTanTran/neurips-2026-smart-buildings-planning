"""Chạy từng cặp v6 Rule trên cùng ca, từ reset đến hết cửa sổ hồi phục."""

import argparse
from contextlib import chdir
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from research.energy.preflush_coil_rollout import compare_action, json_write, make_env
from research.energy.run_coil_hot_water_pilot import ROOT, action_bytes, check_action
from research.energy.run_preflush_coil_pilot import verify_inputs
from research.energy.run_v6_geometry_pilot import metrics, rollout
from research.energy.v6_fan_pressure_policy import candidate_book, policy_type
from research.energy.v6_geometry_policy import load_baseline


DATA = ROOT / "experiments/energy/v6-fan-pressure"
MANIFEST_SHA = "117cce85be2c424b3e04e172b26fbd883f9af393f1973c71149be00c5c43c312"


def protocol():
    data = (DATA / "manifest.json").read_bytes()
    if sha256(data).hexdigest() != MANIFEST_SHA:
        raise ValueError("Manifest pilot lệch SHA-256 đã khóa.")
    return json.loads(data)


def measured_policy(kind, active_steps, observations):
    class MeasuredPolicy(kind):
        def get_action(self, obs):
            self.USE_FAN_PRESSURE_MIDPOINT = self.k < active_steps
            self.pressure_log = {}
            self.before_guard = None
            observations.append(obs.copy())
            return super().get_action(obs)

        def _pressure_trigger(self, group, plan, outside):
            result = super()._pressure_trigger(group, plan, outside)
            self.before_guard = plan["pressure"], int(result.sum())
            return result

        def _dispatch(self, group, *args):
            self.before_guard = None
            before = getattr(self, "energy_cooling_guard_steps", 0)
            plan = super()._dispatch(group, *args)
            raised = before != getattr(self, "energy_cooling_guard_steps", 0)
            if self.before_guard is not None:
                pressure, triggered = self.before_guard
                self.pressure_log[int(self.zone_ahu[group[0]])] = (
                    pressure, plan["pressure"], triggered, raised)
            return plan

    return MeasuredPolicy


def run_arm(starter, case, design, label, kind, controls):
    obs, per_ahu, grid, mass = [], [], {}, {}
    endpoints = design["endpoints"]
    stable = design["stable_steps"]
    active = design["treatment_steps"] if label == "B" else 0
    measured = measured_policy(kind, active, obs)
    midpoints = (kind.PRESSURES[1:] + kind.PRESSURES[:-1]) / 2

    def observe(env, policy, stamp, zones, info, response):
        step = len(per_ahu) + 1
        ahs = env.building.simulator.hvac.air_handler
        names = [f"{ahu}_supply_air_static_pressure_setpoint" for ahu in policy.ahus]
        action = policy.last_action
        rows = []
        for i, (ahu, name) in enumerate(zip(policy.ahus, names, strict=True)):
            physical_ahu = ahs.ahus[int(ahu.rsplit("_", 1)[1]) - 1]
            fans = physical_ahu.compute_intake_fan_energy_rate() + physical_ahu.compute_exhaust_fan_energy_rate()
            pressure = env.action_normalizers[name].setpoint_value(action["continuous_action"][policy.pressure_slot[i]])
            applied = ahs.get_observation(name, env.building.current_timestamp)
            before, final, triggered, raised = policy.pressure_log.get(i, (0., 0., 0, False))
            powered = fans > design["thresholds"]["fan_w"]
            midpoint = powered and final in midpoints
            if raised and (not triggered or final not in policy.PRESSURES
                           or final < min(policy.PRESSURES[-1], before * policy.COOL_PRESSURE_FACTOR)):
                raise ValueError(f"Chốt Phoenix lệch quy tắc tại {stamp}, {ahu}.")
            if midpoint and (step > active or max(abs(pressure - final), abs(applied - final))
                             > design["thresholds"]["pressure_pa"]):
                raise ValueError(f"Lệnh giữa sai lịch hoặc lệch áp suất tại {stamp}, {ahu}.")
            rows.append((fans, float(pressure), float(applied), before, final, triggered, raised, midpoint))
        fan_total = sum(ahu.blower_electrical_energy_rate for ahu in info.air_handler_reward_infos.values())
        if not np.isclose(sum(row[0] for row in rows), fan_total, atol=1e-7):
            raise ValueError(f"Công suất từng AHU lệch tổng công suất quạt trong reward tại {stamp}.")
        per_ahu.append(rows)
        if any(end - stable < step <= end for end in endpoints):
            sim = env.building.simulator
            grid[step] = sim.building.temp.copy()
            mass[step] = sim._solver.interior_mass_temp.copy()

    trace, status, correction = rollout(starter, case, design, {label: measured}, label, endpoints,
                                        controls, observe_step=observe)
    trace.update(zip(("ahu_fan_w", "command_pa", "applied_pa", "before_guard_pa", "after_guard_pa",
                      "trigger_zones", "guard_raised", "powered_midpoint"),
                     np.asarray(per_ahu).transpose(2, 0, 1), strict=True))
    trace["observations"] = np.asarray(obs[:endpoints[-1]])
    status["baseline_cell_source_equal"] = True
    return trace, status, correction, grid, mass


def verify_trace(env, meta, spec, design, baseline, candidate, trace, label):
    a, disabled, actual = baseline(meta, spec), candidate(meta, spec), candidate(meta, spec)
    disabled.USE_FAN_PRESSURE_MIDPOINT = False
    hashes = []
    for pass_index in range(2):
        digest = sha256()
        for index, obs in enumerate(trace["observations"]):
            expected = check_action(a, obs, spec, env)[0]
            disabled_action = check_action(disabled, obs, spec, env)[0]
            compare_action(disabled_action, expected, f"{label} · tắt · lượt {pass_index + 1} · {index + 1}")
            if label == "B":
                actual.USE_FAN_PRESSURE_MIDPOINT = index < design["treatment_steps"]
                applied = check_action(actual, obs, spec, env)[0]
            else:
                applied = expected
            compare_action(applied, {"continuous_action": trace["continuous"][index],
                                     "discrete_action": trace["discrete"][index]},
                           f"Phát lại nhánh {label} · lượt {pass_index + 1} · {index + 1}")
            for payload in action_bytes(applied):
                digest.update(payload)
        hashes.append(digest.hexdigest())
        a.reset()
        disabled.reset()
        actual.reset()
    if hashes[0] != hashes[1]:
        raise ValueError("Reset không tái lập chuỗi lệnh.")
    return dict(steps=len(trace["observations"]), passes=2,
                disabled_byte_match=True, reset_byte_match=True, action_sha256=hashes[0])


def controlled_phoenix(meta, spec, kind):
    """Kích hoạt chốt bằng tải kiểm tra riêng nếu trace Phoenix không tăng áp."""
    policy = measured_policy(kind, 1, [])(meta, spec)
    policy.flush_diagnostic = {"quyết_định": False}
    group = policy.members[0][:1]
    temperature = np.array([policy.comfort[1] + 2.])
    outside = policy.comfort[1] + 8.
    policy.cooling_pressure_enabled = True
    policy.cooling_pressure_streak = np.ones(policy.nz, dtype=int)
    policy.pressure_log = {}
    for load in np.linspace(-1000., 10000., 221):
        policy.cooling_pressure_saturation = np.zeros(policy.nz, dtype=int)
        args = (group, temperature, np.full(1, policy.comfort[0]), np.full(1, policy.comfort[1]),
                np.full(1, load), temperature, outside, 330., np.full(1, .5), True)
        for _ in range(policy.COOL_PRESSURE_MIN_STEPS):
            policy._dispatch(*args)
        before, after, triggered, raised = policy.pressure_log[0]
        if raised:
            if not triggered or after not in policy.PRESSURES or after < min(
                    policy.PRESSURES[-1], before * policy.COOL_PRESSURE_FACTOR):
                raise ValueError("Replay Phoenix tăng áp sai quy tắc.")
            return dict(before_pa=before, after_pa=after, triggered_zones=triggered, load_w=float(load))
    return None


def counts(mask):
    return dict(steps=int(mask.any(axis=1).sum()), ahu_steps=int(mask.sum()))


def timing(trace, mask):
    in_shift = trace["in_shift"].astype(bool)
    flush = trace["preflush"]
    steps = len(mask)
    same = flush[:steps]
    any_flush = flush.any(axis=1)
    openings = np.flatnonzero(in_shift & ~np.r_[False, in_shift[:-1]])
    closings = np.flatnonzero(~in_shift & np.r_[False, in_shift[:-1]])
    prewindow, follows_flush = np.zeros(len(in_shift), dtype=bool), np.zeros(len(in_shift), dtype=bool)
    for opening in openings:
        start = max(0, opening - 42)
        prewindow[start:opening] = True
        end = next((closing for closing in closings if closing > opening), len(in_shift))
        follows_flush[opening:end] = any_flush[start:opening].any()
    in_shift, any_flush, prewindow, follows_flush = (
        series[:steps] for series in (in_shift, any_flush, prewindow, follows_flush))
    groups = {
        "same_preflush_ahu": mask & same,
        "preflush_other_ahu": mask & ~same & any_flush[:, None],
        "prewindow_without_preflush": mask & prewindow[:, None] & ~any_flush[:, None],
        "in_shift_after_same_morning_preflush": mask & in_shift[:, None] & follows_flush[:, None],
        "in_shift_without_same_morning_preflush": mask & in_shift[:, None] & ~follows_flush[:, None],
        "outside_other": mask & ~prewindow[:, None] & ~in_shift[:, None] & ~any_flush[:, None],
    }
    if sum(int(group.sum()) for group in groups.values()) != int(mask.sum()):
        raise ValueError("Phân nhóm thời điểm thay đổi áp suất chưa bao phủ toàn bộ lệnh.")
    return {key: counts(group) for key, group in groups.items()}


def pressure_comparison(a, b, end, design):
    limits = design["thresholds"]
    pa = np.abs(b["applied_pa"][:end] - a["applied_pa"][:end])
    pa_command = np.abs(b["command_pa"][:end] - a["command_pa"][:end])
    powered = np.maximum(a["ahu_fan_w"][:end], b["ahu_fan_w"][:end]) > limits["fan_w"]
    changed = powered & (pa > limits["pressure_pa"]) & (pa_command > limits["pressure_pa"])
    midpoint = b["powered_midpoint"][:end].astype(bool)
    split = design["treatment_steps"]
    first_midpoint = None
    if midpoint.any():
        step, ahu = np.argwhere(midpoint)[0]
        first_midpoint = {
            "step": int(step + 1),
            "ahu": f"ahu_{ahu + 1}",
            "intended_pa": float(b["after_guard_pa"][step, ahu]),
            "commanded_pa": float(b["command_pa"][step, ahu]),
            "applied_pa": float(b["applied_pa"][step, ahu]),
            "fan_w": float(b["ahu_fan_w"][step, ahu]),
        }
    return {
        "powered_midpoint": counts(midpoint), "midpoint_timing": timing(b, midpoint),
        "first_midpoint": first_midpoint,
        "closed_loop_powered_pressure_difference": counts(changed),
        "closed_loop_powered_pressure_treatment": counts(changed[:split]),
        "closed_loop_powered_pressure_recovery": counts(changed[split:]),
        "closed_loop_timing_B": timing(b, changed),
    }


def endpoint_rows(run_a, run_b, design):
    a, b = run_a[0], run_b[0]
    stable = design["stable_steps"]
    limits = design["thresholds"]
    rows = {}
    for end in design["endpoints"]:
        window = slice(end - stable, end)
        tank = np.abs(b["tank_k"][window] - a["tank_k"][window])
        zone = np.max(np.abs(b["zone_k"][window] - a["zone_k"][window]), axis=1)
        grid, mass = (np.array([np.max(np.abs(run_b[i][step] - run_a[i][step]))
                                for step in range(end - stable + 1, end + 1)]) for i in (3, 4))
        state = {
            "tank_k": {"end": float(tank[-1]), "stable_max": float(tank.max())},
            "zone_max_k": {"end": float(zone[-1]), "stable_max": float(zone.max())},
            "grid_max_k": {"end": float(max(grid[-1], mass[-1])), "stable_max": float(max(grid.max(), mass.max()))},
            "cv_grid_max_k": {"end": float(grid[-1]), "stable_max": float(grid.max())},
            "mass_grid_max_k": {"end": float(mass[-1]), "stable_max": float(mass.max())},
        }
        recovered = all(state[key]["stable_max"] < limits[key] for key in ("tank_k", "zone_max_k", "grid_max_k"))
        reference = float(max(a["tank_k"][end - 1], b["tank_k"][end - 1]))
        arms = {}
        for label, run in zip(("A", "B"), (run_a, run_b), strict=True):
            trace, _, correction, _, _ = run
            duration = design["step_seconds"]
            full = metrics(trace, 0, end, duration)
            makeup = correction(end, reference)
            arms[label] = dict(full=full, recovery=metrics(trace, design["treatment_steps"], end, duration),
                               tank_end_k=float(trace["tank_k"][end - 1]), tank_makeup=makeup,
                               score_adjusted_mean=full["score_mean"] + makeup["score"] / end)
        rows[str(end)] = dict(recovered=recovered, state=state, arms=arms,
                              pressure=pressure_comparison(a, b, end, design))
    return rows


def run_case(starter, case, design, downloaded, output):
    verify_inputs(starter, case, design)
    baseline, submitted = load_baseline(ROOT / design["baseline"]["path"], downloaded, design)
    candidate = policy_type(candidate_book(design))
    run_a = run_arm(starter, case, design, "A", baseline, (submitted,))
    run_b = run_arm(starter, case, design, "B", candidate, ())
    for field in ("initial_sha256", "occupancy_sha256"):
        if run_a[1][field] != run_b[1][field]:
            raise ValueError(f"A/B lệch trạng thái đầu hoặc lịch người: {field}.")
    env, meta, spec = make_env(starter, case, design)
    traces = {"A": run_a[0], "B": run_b[0]}
    parity = {label: verify_trace(env, meta, spec, design, baseline, candidate, trace, label)
              for label, trace in traces.items()}
    for (label, replay), run in zip(parity.items(), (run_a, run_b), strict=True):
        if replay["action_sha256"] != run[1]["action_sha256"]:
            raise ValueError(f"Lệnh phát lại lệch simulator · {label}.")
    raised = {label: counts(trace["guard_raised"].astype(bool)) for label, trace in traces.items()}
    phoenix = None
    if case["name"].endswith("/phoenix_4") and any(not summary["steps"] for summary in raised.values()):
        phoenix = {label: controlled_phoenix(meta, spec, kind) for label, kind in (
            ("A", baseline), ("B", candidate))}
    for label, trace in traces.items():
        arrays = {key: value for key, value in trace.items() if isinstance(value, np.ndarray)}
        np.savez_compressed(output / f"{label}.npz", **arrays)
    endpoints = endpoint_rows(run_a, run_b, design)
    result = dict(case=case["name"], manifest_sha256=MANIFEST_SHA, parity=parity, guard=raised,
                  phoenix_controlled=phoenix, status={"A": run_a[1], "B": run_b[1]},
                  endpoints=endpoints)
    json_write(output / "pair.json", result)
    print(f"Hoàn tất cặp {case['name']}. Kết quả: {output / 'pair.json'}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--downloaded", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", required=True)
    args = parser.parse_args()
    design = protocol()
    case = next(case for case in design["cases"] if case["name"].endswith("/" + args.case))
    starter, downloaded, output = args.starter.resolve(), args.downloaded.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with chdir(starter), threadpool_limits(1):
        run_case(starter, case, design, downloaded, output)


if __name__ == "__main__":
    main()
