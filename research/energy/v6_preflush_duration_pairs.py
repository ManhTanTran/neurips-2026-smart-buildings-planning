"""Thu cặp vòng kín, kiểm tiền tố và lập bảng nhãn cho Chat 2."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import gc
from pathlib import Path
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pandas as pd
from smart_buildings.smart_control.simulator import finite_difference_solver as fd
from smart_buildings.smart_control.utils import constants

from research.energy.world_model_preflush import analyze, run
from research.energy.v6_preflush_duration import capture_reward, gate_buildings, meter_ahus, planned, step_sim


def simulate(starter, case, design, original, policy_type, label, fork):
    timer = perf_counter()
    env, meta, spec = run.make_env(starter, case, design)
    cap = design["treatment"]["cap_steps_per_ahu"]

    class ShortPolicy(policy_type):
        limit = cap

    policy = (ShortPolicy if label == "short" else policy_type)(meta, spec)
    # Đối chiếu nhánh đủ với chính lớp notebook trên toàn quỹ đạo.
    reference = original(meta, spec) if label == "full" else None
    obs, _ = env.reset(seed=design["global_seed"])
    sim = env.building.simulator
    occupancy = env.building._occupancy
    tank = sim.hvac.hot_water_system
    solver = sim._solver
    step_seconds = design["step_seconds"]
    dt = timedelta(seconds=step_seconds)
    start = datetime.fromisoformat(case["start"])
    morning = datetime.fromisoformat(case["morning"])
    begin, opening, close, earliest, end = (
        (morning + timedelta(hours=hour) - start) // dt for hour in (2.5, 6, 19, 30, 43)
    )
    schedule = sim.hvac.schedule
    if (end != design["budget"]["max_steps_per_arm"] or sim.time_step_sec != step_seconds
            or not tank.energy_balance or not all(schedule.is_comfort_mode(
                pd.Timestamp(morning + timedelta(hours=hour))) for hour in (6, 30))):
        raise ValueError("Cấu hình lịch, bước thời gian hoặc bồn lệch manifest.")
    perimeter = fd.get_cv_mapping(sim.building.neighbors, position_criterion=fd.CVPositionType.BOUNDARY)
    width, length = fd.get_cv_dimension_tensors(sim.building.cv_size_cm / 100.0, perimeter,
                                                 sim.building.temp.shape)
    mass_capacity, _ = fd.get_interior_mass_terms(sim.building.interior_mass, width, length,
                                                 sim.building.floor_height_cm / 100.0)
    active_mass = solver._mass_coupling > 0
    mass_capacity = mass_capacity.ravel()[solver._solved][active_mass] / 3.6e6
    cv_capacity = solver._capacitance_rate * step_seconds / 3.6e6
    mass_grid = np.empty((end, active_mass.sum()), dtype=np.float32)
    meter = capture_reward(env)
    initial = run.fingerprint(obs, policy, sim, occupancy)
    columns = {key: [] for key in (
        "observation", "continuous", "discrete", "zone_occupancy", "zone_air_k", "in_shift",
        "preflush_ahu", "ahu_run", "ahu_fan_w", "ahu_flow_m3s",
    )}
    values = []
    decision = zone_keys = branch = None
    for index in range(end):
        stamp = start + index * dt
        if env.building.current_timestamp != stamp:
            raise ValueError(f"Đồng hồ simulator lệch ở bước {index}.")
        policy.target_window = begin <= index < opening
        if policy.target_window and decision is None:
            state_at_decision = run.fingerprint(obs, policy, sim, occupancy)
            off = deepcopy(policy)
            off.limit = 0
        else:
            off = None
        probe = None
        if label == "full" and policy.target_window and branch is None and np.any(policy.duration_counts >= cap):
            probe = deepcopy(policy)
            probe.limit = cap
            candidate_state = run.fingerprint(obs, policy, sim, occupancy)
            capped_action = run.check_action(probe, obs, spec, env)[0]
        if fork is not None and index == fork["step"]:
            short_state = run.fingerprint(obs, policy, sim, occupancy)
            if short_state != fork["state_sha256"]:
                raise ValueError("Trạng thái hoặc bộ nhớ policy lệch trước lần cắt đầu.")
        if index == opening and label == "short":
            uncapped = deepcopy(policy)
            uncapped.limit = None
            after_flush = run.check_action(uncapped, obs, spec, env)[0]
        action = run.check_action(policy, obs, spec, env)[0]
        if probe is not None and run.action_bytes(capped_action) != run.action_bytes(action):
            branch = dict(step=index, state_sha256=candidate_state, short_action_sha256=run.action_hash(capped_action),
                          full_action_sha256=run.action_hash(action))
        if fork is not None and index == fork["step"]:
            if run.action_hash(action) != fork["short_action_sha256"]:
                raise ValueError("Lệnh nhánh ngắn khác đề xuất ở lần cắt đầu.")
            branch = fork
        if reference is not None:
            expected = run.check_action(reference, obs, spec, env)[0]
            if run.action_bytes(expected) != run.action_bytes(action) or not np.array_equal(
                planned(reference), planned(policy)
            ):
                raise ValueError(f"Nhánh đủ lệch notebook tại bước {index}.")
        if index == opening and label == "short" and run.action_bytes(after_flush) != run.action_bytes(action):
            raise ValueError("Ảnh hưởng công tắc kéo dài sau 06:00.")
        mask = planned(policy)
        if off is not None and mask.any():
            without_flush = run.check_action(off, obs, spec, env)[0]
            if run.action_bytes(action) == run.action_bytes(without_flush):
                raise ValueError(f"Lần bật đầu không tạo lệnh thực tại bước {index}.")
            decision = dict(step=index, timestamp=stamp.isoformat(), state_sha256=state_at_decision,
                            action_sha256=run.action_hash(action), features=run.feature_row(policy, obs),
                            ahus=[policy.ahus[i] for i in np.flatnonzero(mask)])
        if label == "short" and np.any(policy.duration_counts > cap):
            raise ValueError(f"AHU vượt trần tại bước {index}.")

        columns["observation"].append(obs.copy())
        columns["continuous"].append(action["continuous_action"].copy())
        columns["discrete"].append(action["discrete_action"].copy())
        columns["in_shift"].append(schedule.is_comfort_mode(env.building.current_timestamp))
        columns["preflush_ahu"].append(mask)
        obs, reward, info, response = step_sim(env, action, meter)
        if zone_keys is None:
            zone_keys = sorted(info.zone_reward_infos)
        ahu_values = meter_ahus(env, info, policy, action)
        for key, value in zip(("ahu_run", "ahu_fan_w", "ahu_flow_m3s"), ahu_values, strict=True):
            columns[key].append(value)
        metrics, degrees, air, people = run.native_metrics(info, response, env, reward, zone_keys)
        mass = solver.interior_mass_temp
        cv_temp = sim.building.temp.ravel()[solver._solved]
        values.append((*metrics, float(tank.supply_water_temperature_sensor),
                       cv_capacity @ (cv_temp - 273.15), mass_capacity @ (mass - 273.15),
                       *degrees, policy.flush_diagnostic["oat_k"]))
        columns["zone_air_k"].append(air)
        columns["zone_occupancy"].append(people)
        mass_grid[index] = mass
        if (index + 1) % 260 == 0:
            print(f"{case['id']} · {label} · {index + 1}/{end} bước", flush=True)

    columns["observation"].append(obs.copy())
    trace = {key: np.asarray(data) for key, data in columns.items()}
    trace["mass_k"] = mass_grid
    trace.update(zip(run.METRICS, np.asarray(values).T, strict=True))
    trace["timestamp_s"] = np.arange(end + 1, dtype=np.int64) * step_seconds + int(
        start.replace(tzinfo=timezone.utc).timestamp())
    if not all(np.isfinite(array).all() for array in trace.values()):
        raise ValueError("Trace chứa dữ liệu không hữu hạn.")
    tank_capacity = constants.WATER_HEAT_CAPACITY * constants.WATER_DENSITY * tank._heat_source._water_capacity
    sidecar = dict(initial_sha256=initial, decision=decision, branch=branch, begin=begin, opening=opening, close=close,
                   recovery_earliest=earliest, deadline=end, tank_j_per_k=tank_capacity,
                   action_fields=list(env.action_names), obs_fields=list(meta["observation_field_names"]),
                   zones=zone_keys, ahus=list(policy.ahus), elapsed_seconds=round(perf_counter()-timer, 3))
    return trace, sidecar


def run_arm(folder, label, case, design, args, original, policy_type, provenance, fork=None):
    path, meta_path = (folder / f"{label}.{ext}" for ext in ("npz", "json"))
    identity = dict(case=case, label=label, provenance=provenance, fork=fork)
    if meta_path.exists():
        sidecar = run.read_json(meta_path)
        if sidecar["identity"] != identity or run.digest(path) != sidecar["sha256"]:
            raise ValueError(f"Trace checkpoint lệch checksum hoặc provenance · {case['id']}/{label}.")
        return path, sidecar
    print(f"{case['id']} · {label} · bắt đầu {case['name']}", flush=True)
    trace, sidecar = simulate(args.starter, case, design, original, policy_type, label, fork)
    temp = path.with_suffix(".tmp")
    with ZipFile(temp, "w", compression=ZIP_DEFLATED, compresslevel=1) as archive:
        for key, values in trace.items():
            with archive.open(key + ".npy", "w", force_zip64=True) as entry:
                np.lib.format.write_array(entry, values, allow_pickle=False)
    temp.replace(path)
    sidecar.update(identity=identity, sha256=run.digest(path))
    run.save_json(meta_path, sidecar)
    del trace
    gc.collect()
    return path, sidecar


def score_pair(case, design, full_file, short_file, full_meta, short_meta):
    for key in ("initial_sha256", "decision", "branch", "begin", "opening", "close", "recovery_earliest",
                "deadline", "tank_j_per_k", "action_fields", "obs_fields", "zones", "ahus"):
        if full_meta[key] != short_meta[key]:
            raise ValueError(f"Trạng thái hoặc schema nhánh ngắn/đủ lệch ở {key}.")
    decision = full_meta["decision"]
    begin, opening, close, deadline = (full_meta[k] for k in ("begin", "opening", "close", "deadline"))
    start = decision["step"] if decision else begin
    seconds = design["step_seconds"]
    thresholds = design["thresholds"]
    with (np.load(full_file, allow_pickle=False) as full, np.load(short_file, allow_pickle=False) as short,
          ZipFile(full_file) as full_zip, ZipFile(short_file) as short_zip):
        if any(not np.array_equal(full[key], short[key]) for key in ("zone_occupancy", "timestamp_s", "oat_k")):
            raise ValueError("Lịch, số người theo phòng hoặc thời tiết lệch giữa hai nhánh.")
        differences = (np.any(full["continuous"] != short["continuous"], axis=1)
                       | np.any(full["discrete"] != short["discrete"], axis=1))
        indices = np.flatnonzero(differences)
        first = int(indices[0]) if len(indices) else None
        fork = full_meta["branch"]
        if first != (fork["step"] if fork else None):
            raise ValueError("Lần đổi lệnh đầu lệch đối chiếu cùng trạng thái trên nhánh đủ.")
        if first is not None and (decision is None or not (start + design["treatment"]["cap_steps_per_ahu"]
                                                           <= first < opening)):
            raise ValueError("Lần đổi lệnh đầu nằm ngoài cửa sổ được phép theo trần.")
        prefix = first if first is not None else deadline
        fields = ("observation", "timestamp_s", "continuous", "discrete", "zone_occupancy", "preflush_ahu",
                  "score", "tank_k", "zone_air_k", "mass_k", "ahu_fan_w", "ahu_flow_m3s")
        prefix_hash = run.arrays_hash(full, full_zip, fields, prefix)
        if run.arrays_hash(short, short_zip, fields, prefix) != prefix_hash:
            raise ValueError("Tiền tố của hai nhánh lệch byte trước lần cắt.")
        arms = dict(full=full, short=short)
        end, spread, recovered = analyze.recovery(arms, [full_file, short_file], full_meta, thresholds,
                                                   design["windows"]["stable_steps"])
        if first is None:
            recovered = False
            end = deadline
        metrics = {k: dict(
            total=analyze.measures(trace, start, end, seconds),
            dawn=analyze.measures(trace, start, opening, seconds),
            shift=analyze.measures(trace, opening, close, seconds),
            recovery=analyze.measures(trace, close, end, seconds),
            deadline=analyze.measures(trace, start, deadline, seconds),
        ) for k, trace in arms.items()}
        delta = {window: {k: metrics["short"][window][k] - metrics["full"][window][k]
                          for k in metrics["full"][window]}
                 for window in metrics["full"]}
        relevant = slice(begin, opening)
        run_full, run_short = (trace["ahu_run"][relevant] for trace in (full, short))
        loaded = ((full["ahu_fan_w"][relevant] > design["treatment"]["fan_w"])
                  & (full["ahu_flow_m3s"][relevant] > design["treatment"]["flow_m3s"]))
        cuts = (run_full == 1) & (run_short == 0) & loaded & full["preflush_ahu"][relevant]
        ahus = [dict(ahu=ahu, loaded_run_cut_steps=int(cuts[:, i].sum()),
                     run_changed_steps=int((run_full[:, i] != run_short[:, i]).sum()),
                     full_preflush_steps=int(full["preflush_ahu"][relevant, i].sum()),
                     short_preflush_steps=int(short["preflush_ahu"][relevant, i].sum()),
                     delta_dawn_fan_kwh=float((short["ahu_fan_w"][relevant, i]
                                               - full["ahu_fan_w"][relevant, i]).sum() * seconds / 3.6e6))
                for i, ahu in enumerate(full_meta["ahus"])]
        tolerance = thresholds["comfort_gate_score_per_occupied_step"]
        comfort_violation = delta["total"]["comfort_occupied_per_step"] > tolerance
        score = delta["total"]["score"] if recovered else None
        if first is None:
            status = "khong_bat" if decision is None else "khong_doi_lenh"
        elif not recovered:
            status = "kiem_duyet"
        elif abs(score) <= thresholds["near_tie_score_total"]:
            status = "gan_hoa"
        else:
            status = "loi" if score < 0 else "hai"
        return dict(id=case["id"], building=case["building"], climate=case["climate"], morning=case["morning"],
                    scenario=case["name"], status=status, decision=decision, recovery_step=end,
                    end_simulator_time=str(np.datetime64(int(full["timestamp_s"][end]), "s")),
                    recovered=recovered, tank_spread_k=spread[0], zone_spread_k=spread[1], mass_spread_k=spread[2],
                    comfort_violation=bool(comfort_violation), label_short_minus_full=score,
                    changed_steps_dawn=int(differences[relevant].sum()), changed_steps_to_end=int(differences[start:end].sum()),
                    loaded_cut_steps_any_ahu=int(cuts.any(axis=1).sum()), first_changed_step=first,
                    prefix_steps=prefix, prefix_sha256=prefix_hash, branch=fork, ahus=ahus, arms=metrics, delta=delta,
                    trace_sha256={"full": full_meta["sha256"], "short": short_meta["sha256"]})


def run_pairs(args, design, original, policy_type, provenance):
    audit = []
    for ident in design["audit"]:
        path = args.output / f"audit-{ident}.json"
        if path.exists():
            entry = run.read_json(path)
            if entry["provenance"] != {k: v for k, v in provenance.items() if k != "pair_runner_sha256"}:
                raise ValueError("Checkpoint audit lệch provenance.")
            if entry["case"] != ident or entry["building"] not in design["split"]["train"]:
                raise ValueError("Checkpoint audit nằm ngoài train.")
            audit.append(entry)
    if len(gate_buildings(audit)) < 2:
        raise ValueError("Replay chưa xác minh cắt RUN dưới tải trên ít nhất hai tòa train.")
    if (args.output / "failure-audit.json").exists():
        raise ValueError("Audit đã ghi lỗi replay. Kiểm bằng chứng trước khi chạy cặp.")
    cases = {case["id"]: case for case in design["cases"] if case["split"] == "train"
             and case["building"] in design["split"]["train"]}
    if args.case and set(args.case) - set(cases):
        raise ValueError("Chỉ chạy các ca train khóa sẵn; giữ kín tòa xác nhận.")
    if len({(case["building"], case["morning"]) for case in cases.values()}) != len(cases):
        raise ValueError("Manifest có buổi trùng.")
    provenance = dict(provenance, pair_runner_sha256=run.digest(Path(__file__)))
    for ident in args.case or cases:
        case = cases[ident]
        run.verify_inputs(args.starter, case, design)
        folder = args.output / ident
        folder.mkdir(exist_ok=True)
        full_file, full_meta = run_arm(folder, "full", case, design, args, original, policy_type, provenance)
        short_file, short_meta = run_arm(folder, "short", case, design, args, original, policy_type, provenance,
                                         full_meta["branch"])
        row = score_pair(case, design, full_file, short_file, full_meta, short_meta)
        run.save_json(folder / "pair.json", dict(row, provenance=provenance))
        print(f"{ident} · {row['status']} · Δ {row['label_short_minus_full']}", flush=True)

