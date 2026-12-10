"""Chấm pilot SAT ghép cặp từ reset tới cùng mốc hồi phục cho mọi ca."""

import argparse
from contextlib import chdir
from datetime import datetime, timedelta
from hashlib import sha256
import json
import logging
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from research.energy.preflush_coil_policy import digest
from research.energy.run_coil_hot_water_pilot import J_PER_KWH, action_bytes, check_action
from research.energy.run_preflush_coil_pilot import verify_inputs
from research.energy.run_v6_sat_midpoint import EXPERIMENT, SCREEN, load_policies, rollout, verify_replay
from research.energy.world_model_preflush.run import reduce_priority, save_json

MANIFEST = EXPERIMENT / "pilot-manifest.json"
METRICS = ("fan_w", "cooling_w", "pump_w", "gas_w", "carbon_kg", "comfort", "energy", "carbon", "score")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def compare(trace_a, trace_b, case):
    for key in ("people", "in_shift"):
        if not np.array_equal(trace_a[key], trace_b[key]):
            raise ValueError(f"{case['id']} · Nhánh A và B lệch {key}.")
    equal_commands = ((trace_a["continuous"] == trace_b["continuous"]).all(axis=1)
                      & (trace_a["discrete"] == trace_b["discrete"]).all(axis=1))
    deltas = {"zone_k": np.abs(trace_b["air_k"] - trace_a["air_k"]).max(axis=1),
              "tank_k": np.abs(trace_b["tank_k"] - trace_a["tank_k"])}
    rows = []
    for offset in range(0, len(equal_commands), 20):
        block = slice(offset, offset + 20)
        rows.extend(np.abs(trace_b["mass_k"][block] - trace_a["mass_k"][block]).max(axis=1))
    return equal_commands, {**deltas, "mass_k": np.asarray(rows)}


def compare_screen(trace, case, screen_dir, screen_results):
    row = next(item for item in screen_results["cases"] if item["case"]["id"] == case["id"])
    path = screen_dir / f"screen-{case['id']}.npz"
    if digest(path) != row["trace_sha256"]:
        raise ValueError("Trace sàng lọc không khớp checksum.")
    with np.load(path, allow_pickle=False) as archive:
        for key in ("observation", "continuous", "discrete", "loads", "people", "metrics", "preflush"):
            expected = archive[key]
            if not np.array_equal(trace[key][:len(expected)], expected):
                raise ValueError(f"Pilot A lệch trace sàng lọc ở {case['id']}, trường {key}.")
    return row


def verify_candidate(case, trace, env, meta, spec, candidate, protocol, treatment):
    policy = candidate(meta, spec)
    checksums = []
    for _ in range(2):
        policy.reset()
        policy.SAT_MIDPOINT_ENABLED = True
        checksum = sha256()
        for step, obs in enumerate(trace["observation"]):
            if step == treatment:
                policy.SAT_MIDPOINT_ENABLED = False
            action = check_action(policy, obs.copy(), spec, env)[0]
            expected = dict(continuous_action=trace["continuous"][step],
                            discrete_action=trace["discrete"][step])
            if action_bytes(action) != action_bytes(expected):
                raise ValueError(f"{case['id']} · Replay ứng viên vòng kín lệch bước {step}.")
            checksum.update(b"".join(action_bytes(action)))
        checksums.append(checksum.hexdigest())
    if checksums[0] != checksums[1]:
        raise ValueError("Reset không lặp lại chuỗi lệnh B.")
    slots = [policy.sat_slot[policy.ahus.index(name)] for name in policy.ahus]
    commands = trace["continuous"][:, slots]
    midpoint = np.column_stack([
        np.isin(commands[:, index], np.float32(policy._encode(
            f"{name}_supply_air_temperature_setpoint", policy.sat_midpoints, 285., 305.)))
        for index, name in enumerate(policy.ahus)
    ])
    loads = trace["loads"]
    cooling = ((loads[:, :, 0] == 1) & (loads[:, :, 1] > protocol["minimum_flow_m3_s"])
               & (loads[:, :, 2] > protocol["minimum_cooling_w"]))
    if midpoint[treatment:].any():
        raise ValueError("Ứng viên vẫn dùng trung điểm sau khi tắt.")
    return dict(sha256=checksums[0], reset_byte_parity=True, closed_loop_byte_parity=True,
                midpoint_steps=int(midpoint.any(axis=1).sum()),
                midpoint_under_load_steps=int((midpoint & cooling).any(axis=1).sum()),
                midpoint_under_load_by_ahu=dict(zip(policy.ahus, (midpoint & cooling).sum(axis=0).tolist(),
                                                      strict=True)))


def summaries(trace, start, end, duration):
    selection = slice(start, end)
    data = dict(zip(METRICS, trace["metrics"][selection].T, strict=True))
    occupied = trace["people"][selection].sum(axis=1) > 0
    shift = trace["in_shift"][selection]
    dt_kwh = duration / J_PER_KWH
    comfort = data["comfort"]
    degrees = trace["degree_people"][selection].sum(axis=0) * duration / 3600
    return dict(
        occupied_steps=int(occupied.sum()), scheduled_steps=int(shift.sum()),
        occupied_comfort_mean=float(comfort[occupied].mean()) if occupied.any() else None,
        shift_comfort_mean=float(comfort[shift].mean()) if shift.any() else None,
        occupied_k_person_hour=float(degrees[0]), occupied_cold_k_person_hour=float(degrees[1]),
        occupied_hot_k_person_hour=float(degrees[2]), carbon_kg=float(data["carbon_kg"].sum()),
        score_total=float(data["score"].sum()),
        **{k + "_mean": float(data[k].mean()) for k in ("comfort", "energy", "carbon", "score")},
        **{k + "_kwh": float(data[k + "_w"].sum() * dt_kwh) for k in ("fan", "cooling", "pump", "gas")},
    )


def run_pair(starter, case, protocol, design, screen_dir, screen_results, out, reference, candidate):
    verify_inputs(starter, case, protocol)
    treatment = design["treatment_steps"]
    horizon = design["recovery"]["deadline_steps"]
    trace_a, meta_a, _, _, _ = rollout(
        starter, case, protocol, reference, horizon, thermal=True)
    row = compare_screen(trace_a, case, screen_dir, screen_results)
    trace_b, meta_b, env, public_meta, spec = rollout(
        starter, case, protocol, candidate, horizon, thermal=True, disable_at=treatment,
        initial_reference=reference)
    if meta_a != meta_b:
        raise ValueError(f"{case['id']} · Dấu vết trạng thái reset hoặc thứ tự trường lệch.")
    equal, thermal = compare(trace_a, trace_b, case)
    a_replay = verify_replay(case, protocol, trace_a, env, public_meta, spec, reference, candidate,
                             disable_at=treatment)
    b_replay = verify_candidate(case, trace_b, env, public_meta, spec, candidate, protocol, treatment)
    fields = ("metrics", "people", "in_shift", "degree_people", "tank_k", "air_k", "preflush")
    path = out / f"{case['id']}.npz"
    arrays = {f"{arm}_{key}": trace[key] for arm, trace in (("a", trace_a), ("b", trace_b)) for key in fields}
    np.savez_compressed(path, **arrays, equal=equal, **thermal)
    result = dict(case=case, screened_changes_under_load=row["steps"]["changed_under_load"],
                  screen_byte_parity=True, metadata=meta_a, trace_sha256=digest(path),
                  occupancy_sha256=sha256(trace_a["people"].tobytes()).hexdigest(),
                  pilot_manifest_sha256=digest(MANIFEST),
                  A_replay=a_replay, B_replay=b_replay)
    save_json(out / f"{case['id']}.json", result)
    return result, arrays | thermal | {"equal": equal}


def agreement(arrays, recovery):
    return ((arrays["zone_k"] <= recovery["zone_max_k"])
            & (arrays["tank_k"] <= recovery["tank_k"])
            & (arrays["mass_k"] <= recovery["mass_max_k"]))


def case_result(row, arrays, protocol, design, end):
    duration = protocol["step_seconds"]
    treatment = design["treatment_steps"]
    ranges = {"total": (0, end), "treatment": (0, treatment), "recovery": (treatment, end)}
    arms = {}
    for label in ("A", "B"):
        prefix = label.lower() + "_"
        trace = {key.removeprefix(prefix): value for key, value in arrays.items()
                 if key.startswith(prefix)}
        arms[label] = {phase: summaries(trace, *window, duration) for phase, window in ranges.items()}
        arms[label].update(tank_end_k=float(trace["tank_k"][end-1]),
                           zone_mean_end_k=float(trace["air_k"][end-1].mean()),
                           preflush_steps=int(trace["preflush"][:end].any(axis=1).sum()))
    delta = {}
    for phase in ranges:
        a, b = arms["A"][phase], arms["B"][phase]
        delta[phase] = {key: b[key] - a[key] for key in a
                        if a[key] is not None and b[key] is not None}
    if design["recovery"]["earliest_steps"] > end:
        raise ValueError("Mốc chấm nằm trước cửa sổ hồi phục đã khóa.")
    start = datetime.fromisoformat(row["case"]["start"])
    maxima = {key: float(arrays[key][end-1]) for key in ("tank_k", "zone_k", "mass_k")}
    maxima_12 = {key: float(arrays[key][end-design["recovery"]["stable_steps"]:end].max())
                 for key in maxima}
    return dict(**row, endpoint=(start + timedelta(seconds=duration * end)).isoformat(sep=" "),
                end_delta_k=maxima, stable_window_max_delta_k=maxima_12,
                changed_action_steps=int((~arrays["equal"][:end]).sum()), arms=arms, deltas=delta)


def aggregate(collected, protocol, design, out):
    recovery = design["recovery"]
    common = np.logical_and.reduce([agreement(arrays, recovery) for _, arrays in collected])
    stable = recovery["stable_steps"]
    converged = next((end for end in range(recovery["earliest_steps"], recovery["deadline_steps"] + 1)
                      if common[end-stable:end].all()), None)
    end = converged or recovery["deadline_steps"]
    cases = [case_result(row, arrays, protocol, design, end) for row, arrays in collected]
    deltas = [case["deltas"]["total"] for case in cases]
    mean_delta = {key: float(np.mean([delta[key] for delta in deltas]))
                  for key in sorted(set.intersection(*(set(delta) for delta in deltas)))}
    gates = design["gates"]
    control = next(case for case in cases if case["case"]["id"] == "phoenix4")
    checks = dict(
        recovered=converged is not None,
        real_cooling=any(case["screened_changes_under_load"] and case["B_replay"]["midpoint_under_load_steps"]
                         for case in cases),
        control_parity=control["changed_action_steps"] == control["arms"]["B"]["preflush_steps"] == 0,
        occupied_comfort=all(delta.get("occupied_comfort_mean", 0.) <= gates["mean_occupied_comfort_max_increase"]
                             for delta in deltas),
        shift_comfort=all(delta.get("shift_comfort_mean", 0.) <= gates["mean_shift_comfort_max_increase"]
                          for delta in deltas),
        worst_case=all(case["deltas"]["total"]["score_total"] <=
                       case["arms"]["A"]["total"]["score_total"] * gates["worst_case_max_relative_increase"]
                       for case in cases),
        score=mean_delta["score_mean"] < -gates["mean_score_decrease_per_step"],
    )
    save_json(out / "pilot-results.json", dict(pilot_manifest_sha256=digest(MANIFEST),
                                              screen_manifest_sha256=digest(SCREEN),
                                              endpoint_steps=end, cases=cases, paired_mean_delta=mean_delta,
                                              checks=checks, passed=all(checks.values())))
    print(f"Pilot {'đạt' if all(checks.values()) else 'trượt'} · bước cuối chung {end}.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--screen-trace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol, design = read_json(SCREEN), read_json(MANIFEST)
    starter, screen_dir, out = args.starter.resolve(), args.screen_trace.resolve(), args.output.resolve()
    screened = read_json(screen_dir / "screen-results.json")
    if screened["manifest_sha256"] != digest(SCREEN) or not screened["proceed"]:
        raise ValueError("Sàng lọc chưa thỏa điều kiện mở pilot.")
    out.mkdir(parents=True, exist_ok=True)
    reduce_priority()
    logging.basicConfig(level=logging.ERROR)
    with chdir(starter), threadpool_limits(1):
        reference, candidate = load_policies(protocol)
        cases = {case["id"]: case for case in protocol["cases"]}
        collected = [run_pair(starter, cases[key], protocol, design, screen_dir, screened,
                              out, reference, candidate) for key in design["cases"]]
    aggregate(collected, protocol, design, out)


if __name__ == "__main__":
    main()
