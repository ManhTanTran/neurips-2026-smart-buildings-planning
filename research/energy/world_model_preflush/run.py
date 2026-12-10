"""Thu quỹ đạo bật/tắt từ cùng tiền tố xác định của v6 Rule."""
import argparse
from contextlib import chdir
from copy import deepcopy
import ctypes
from datetime import datetime, timedelta, timezone
import gc
from hashlib import sha256
from importlib.metadata import version
import json
import logging
import os
from pathlib import Path
import pickle
import platform
import random
import shutil
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

# Các thư viện đọc biến này khi import. Chạy tuần tự cùng pilot RLS.
for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np
import pandas as pd
from smart_buildings.smart_control.simulator import finite_difference_solver as fd
from smart_buildings.smart_control.utils import constants
from threadpoolctl import threadpool_limits

from research.energy.preflush_coil_policy import ROOT, digest
from research.energy.preflush_coil_rollout import make_env
from research.energy.run_coil_hot_water_pilot import J_PER_KWH, action_bytes, check_action, notebook_policy
from research.energy.run_preflush_coil_pilot import verify_inputs

MANIFEST = ROOT / "experiments/energy/world-model-preflush/manifest.json"
METRICS = ("fan_w", "cooling_w", "pump_w", "gas_w", "carbon_kg", "comfort", "energy",
           "carbon_score", "score", "tank_k", "envelope_kwh", "mass_kwh", "occupied_degree_people_k",
           "occupied_cold_degree_people_k", "occupied_hot_degree_people_k", "oat_k")


def save_json(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")
    temp.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_protocol():
    manifest_hash = digest(MANIFEST)
    if manifest_hash != MANIFEST.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("Manifest không khớp checksum đã khóa.")
    return read_json(MANIFEST), manifest_hash


def reduce_priority():
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
        if not kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x4000):
            raise ctypes.WinError(ctypes.get_last_error())
    elif hasattr(os, "nice"):
        os.nice(8)


def available_ram_mib():
    if os.name == "nt":
        class MemoryStatus(ctypes.Structure):
            _fields_ = (("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                        ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                        ("page_total", ctypes.c_uint64), ("page_available", ctypes.c_uint64),
                        ("virtual_total", ctypes.c_uint64), ("virtual_available", ctypes.c_uint64),
                        ("extended", ctypes.c_uint64))
        status = MemoryStatus(ctypes.sizeof(MemoryStatus))
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise OSError("Không đọc được RAM khả dụng.")
        return status.available // 2**20
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        return int(next(line.split()[1] for line in meminfo.read_text().splitlines()
                        if line.startswith("MemAvailable:"))) // 1024
    return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 2**20


def policy_with_switch(reference):
    class PairedV6(reference):
        suppress = False

        def _outside_air_plan(self, *args):
            # Giữ nguyên cập nhật lịch sử OAT, chốt lạnh và phần điều khiển CMA.
            if self.suppress:
                return None
            return super()._outside_air_plan(*args)

    return PairedV6


def action_hash(action):
    return sha256(b"".join(action_bytes(action))).hexdigest()


def fingerprint(obs, policy, sim, occupancy):
    state = {key: value for key, value in vars(policy).items()
             if key not in ("suppress", "WARM_MARGIN_K")}
    # Băm trường nhiệt, bộ nhớ policy, RNG công khai và trạng thái RNG của người.
    # RNG Numba được reset qua constructor có seed và kiểm tra bằng phát lại.
    data = (obs, state, sim.building.temp, sim._solver._mass_temp,
            sim.hvac.hot_water_system.supply_water_temperature_sensor,
            random.getstate(), np.random.get_state(), occupancy._random_state.get_state())
    return sha256(pickle.dumps(data, protocol=5)).hexdigest()


def feature_row(policy, obs):
    diagnostic = policy.flush_diagnostic
    estimate, _, _, seen = policy.debug
    return dict(oat_k=diagnostic["oat_k"], oat_24h_k=diagnostic["oat_24h_k"],
                warm_gap_k=float(policy.comfort[1] - policy.WARM_MARGIN_K - np.max(estimate)),
                outside_advantage_k=float(np.mean(estimate) - diagnostic["oat_k"]),
                min_room_buffer_k=float(np.minimum(estimate, seen).min() - policy.comfort[0]),
                max_room_k=float(np.max(seen)), hours_to_open=diagnostic["chờ_giờ"],
                public_occupancy=float(obs[policy.count_col]))


def native_metrics(info, response, env, reward, zone_keys):
    weights = env.reward_function.weights
    comfort = -weights["productivity_weight"] * response.normalized_productivity_regret
    energy = weights["energy_cost_weight"] * response.normalized_energy_cost
    carbon = weights["carbon_emission_weight"] * response.normalized_carbon_emission
    if not np.isclose(comfort + energy + carbon, -reward, atol=1e-8, rtol=1e-6):
        raise ValueError("Điểm thành phần lệch reward chính thức.")
    zones = [info.zone_reward_infos[key] for key in zone_keys]
    occupancy = np.array([z.average_occupancy for z in zones])
    cold = sum(max(0., z.heating_setpoint_temperature - z.zone_air_temperature)
               * z.average_occupancy for z in zones)
    hot = sum(max(0., z.zone_air_temperature - z.cooling_setpoint_temperature)
              * z.average_occupancy for z in zones)
    air = np.array([z.zone_air_temperature for z in zones])
    ahus = info.air_handler_reward_infos.values()
    fan = sum(ahu.blower_electrical_energy_rate for ahu in ahus)
    cooling = sum(abs(ahu.air_conditioning_electrical_energy_rate) for ahu in ahus)
    pump = sum(b.pump_electrical_energy_rate for b in info.boiler_reward_infos.values())
    gas = env.reward_function._sum_natural_gas_energy_rate(info)
    if not np.isclose(fan + cooling + pump, env.reward_function._sum_electricity_energy_rate(info)):
        raise ValueError("Thiếu thành phần điện.")
    return (fan, cooling, pump, gas, response.carbon_emitted, comfort, energy, carbon,
            -reward), (cold + hot, cold, hot), air, occupancy


def simulate(starter, case, protocol, label, policy_type, selected=None, max_steps=None):
    timer = perf_counter()
    env, meta, spec = make_env(starter, case, protocol)
    policy = policy_type(meta, spec)
    obs, _ = env.reset(seed=protocol["global_seed"])
    sim = env.building.simulator
    occupancy_model = env.building._occupancy
    tank = sim.hvac.hot_water_system
    capacity = constants.WATER_HEAT_CAPACITY * constants.WATER_DENSITY * tank._heat_source._water_capacity
    start = datetime.fromisoformat(case["start"])
    morning = datetime.fromisoformat(case["morning"])
    dt = timedelta(seconds=protocol["step_seconds"])
    begin, opening, close, earliest, end = [
        (morning + timedelta(hours=hours) - start) // dt for hours in (2.5, 6, 19, 30, 43)]
    if max_steps is not None:
        end = max_steps
    schedule = sim.hvac.schedule
    if (end != protocol["budget"]["max_steps_per_arm"] or sim.time_step_sec != dt.total_seconds()
            or not tank.energy_balance or env.building.current_timestamp != start
            or not schedule.is_comfort_mode(pd.Timestamp(morning + timedelta(hours=6)))
            or not schedule.is_comfort_mode(pd.Timestamp(morning + timedelta(hours=30)))):
        raise ValueError("Khung giờ, bồn hoặc trạng thái reset lệch manifest.")
    initial = fingerprint(obs, policy, sim, occupancy_model)
    solver = sim._solver
    perimeter = fd.get_cv_mapping(sim.building.neighbors, position_criterion=fd.CVPositionType.BOUNDARY)
    width, length = fd.get_cv_dimension_tensors(sim.building.cv_size_cm / 100.0, perimeter,
                                                 sim.building.temp.shape)
    mass_capacity, _ = fd.get_interior_mass_terms(sim.building.interior_mass, width, length,
                                                 sim.building.floor_height_cm / 100.0)
    active_mass = solver._mass_coupling > 0
    mass_capacity = mass_capacity.ravel()[solver._solved][active_mass] / J_PER_KWH
    cv_capacity = solver._capacitance_rate * dt.total_seconds() / J_PER_KWH
    measured = None
    original_reward = env.get_reward_info_and_response

    def capture_reward():
        nonlocal measured
        measured = original_reward()
        return measured

    env.get_reward_info_and_response = capture_reward
    columns = {key: [] for key in ("observation", "continuous", "discrete", "zone_occupancy",
                                  "zone_air_k", "in_shift", "preflush_ahu")}
    mass_grid = np.empty((end, active_mass.sum()), dtype=np.float32)
    values = []
    candidates = {}
    zone_keys = None
    boundary = None
    candidate_policies = {}
    near_selected = selected is not None and selected["kind"] == "sat_nguong"

    for step in range(end):
        stamp = start + step * dt
        if env.building.current_timestamp != stamp:
            raise ValueError(f"Đồng hồ simulator lệch ở bước {step}.")
        in_window = begin <= step < opening
        if label == "off" and step == begin:
            candidate_policies = {"v6": deepcopy(policy)}
            if case["stratum_priority"] == "sat_nguong":
                candidate_policies["sat_nguong"] = deepcopy(policy)
                candidate_policies["sat_nguong"].WARM_MARGIN_K += protocol["treatment"]["near_gap_k"]
        policy.suppress = label == "off" and in_window
        near_on = (label == "on" and near_selected
                   and selected["step"] <= step < opening)
        policy.WARM_MARGIN_K = policy_type.WARM_MARGIN_K + (
            protocol["treatment"]["near_gap_k"] if near_on else 0.0)
        before = None
        if (in_window and label == "off" and candidate_policies
                or label != "off" and selected is not None and step == selected["step"]):
            before = fingerprint(obs, policy, sim, occupancy_model)
        action = check_action(policy, obs, spec, env)[0]
        if label == "off" and in_window:
            for kind, probe in list(candidate_policies.items()):
                proposed = check_action(probe, obs, spec, env)[0]
                if action_bytes(proposed) != action_bytes(action):
                    if not probe.flush_plans:
                        raise ValueError("Đề xuất đổi lệnh khi chưa có kế hoạch preflush.")
                    candidates[kind] = dict(kind=kind, step=step, stamp=stamp.isoformat(),
                                            state_hash=before, on_action_hash=action_hash(proposed),
                                            off_action_hash=action_hash(action), features=feature_row(policy, obs),
                                            active_ahus=[plan["ahu"] for plan in probe.flush_plans])
                    del candidate_policies[kind]
        if label != "off" and selected is not None and step == selected["step"]:
            boundary = before
            if before != selected["state_hash"]:
                raise ValueError("Trạng thái simulator hoặc bộ nhớ policy lệch lúc rẽ nhánh.")
            if label == "on" and action_hash(action) != selected["on_action_hash"]:
                raise ValueError("Lệnh ON thực khác lệnh đề xuất đã khóa.")

        columns["observation"].append(obs.copy())
        columns["continuous"].append(action["continuous_action"].copy())
        columns["discrete"].append(action["discrete_action"].copy())
        columns["in_shift"].append(schedule.is_comfort_mode(env.building.current_timestamp))
        active_ahus = np.zeros(policy.na, dtype=bool)
        for plan in policy.flush_plans:
            active_ahus[plan["ahu"]] = True
        columns["preflush_ahu"].append(active_ahus)
        measured = None
        obs, reward, terminal, truncated, _ = env.step(action)
        if measured is None or terminal or truncated or not np.isfinite(reward):
            raise ValueError(f"Lệnh bị từ chối, thiếu reward hoặc simulator dừng ở bước {step}.")
        info, response = measured
        if zone_keys is None:
            zone_keys = sorted(info.zone_reward_infos)
        meters, degree_people, air, people = native_metrics(info, response, env, reward, zone_keys)
        mass = solver.interior_mass_temp
        cv_temp = sim.building.temp.ravel()[solver._solved]
        outside = policy.flush_diagnostic["oat_k"]
        values.append((*meters, float(tank.supply_water_temperature_sensor),
                       cv_capacity @ (cv_temp - 273.15), mass_capacity @ (mass - 273.15),
                       *degree_people, outside))
        columns["zone_air_k"].append(air)
        columns["zone_occupancy"].append(people)
        mass_grid[step] = mass
        if (step + 1) % 260 == 0:
            print(f"{case['id']} · {label} · {step + 1}/{end} bước", flush=True)

    columns["observation"].append(obs.copy())
    trace = {key: np.asarray(data) for key, data in columns.items()}
    trace["mass_k"] = mass_grid
    line_values = np.asarray(values)
    trace.update(zip(METRICS, line_values.T, strict=True))
    trace["timestamp_s"] = np.arange(end + 1, dtype=np.int64) * int(dt.total_seconds()) + int(
        start.replace(tzinfo=timezone.utc).timestamp())
    if not all(np.isfinite(data).all() for data in trace.values()):
        raise ValueError("Trace có số đo không hữu hạn.")
    run = dict(label=label, initial_hash=initial, boundary_hash=boundary, candidates=candidates,
               begin=begin, opening=opening, close=close, recovery_earliest=earliest,
               deadline=end, tank_j_per_k=capacity, obs_fields=meta["observation_field_names"],
               zones=zone_keys, ahus=list(policy.ahus), action_fields=list(env.action_names),
               seconds=round(perf_counter() - timer, 3))
    return trace, run


def choose_candidate(case, candidates):
    nominal = candidates.get("v6")
    near = candidates.get("sat_nguong")
    if case["stratum_priority"] == "v6" or not near:
        return nominal
    if nominal and nominal["step"] <= near["step"]:
        return nominal
    return near


def arrays_hash(trace, archive, fields, end):
    checksum = sha256()
    for field in fields:
        if field == "mass_k":
            with archive.open("mass_k.npy") as source:
                if np.lib.format.read_magic(source) != (1, 0):
                    raise ValueError("Phiên bản mảng nhiệt khối lệch schema.")
                (_, width), _, dtype = np.lib.format.read_array_header_1_0(source)
                remaining = end * width * dtype.itemsize
                while remaining:
                    chunk = source.read(min(remaining, 4 * 2**20))
                    if not chunk:
                        raise ValueError("Thiếu dữ liệu khi đọc tiền tố khối nhiệt.")
                    checksum.update(chunk)
                    remaining -= len(chunk)
        else:
            last = end + (field in ("observation", "timestamp_s"))
            checksum.update(trace[field][:last].tobytes())
    return checksum.hexdigest()


def run_arm(folder, label, provenance, starter, case, protocol, policy_type, decision):
    npz = folder / f"{label}.npz"
    sidecar = folder / f"{label}.json"
    identity = dict(provenance=provenance, case=case, decision=decision)
    if sidecar.exists():
        previous = read_json(sidecar)
        if previous["identity"] != identity or digest(npz) != previous["sha256"]:
            raise ValueError(f"Provenance hoặc checksum nhánh {label} lệch. Dùng thư mục mới.")
        print(f"{case['id']} · {label} · dùng lại trace đã kiểm checksum", flush=True)
        return previous

    if available_ram_mib() < protocol["budget"]["minimum_available_ram_mib"]:
        raise MemoryError("RAM dưới ngưỡng đã khóa. Có thể tiếp tục từ nhánh đã lưu.")
    print(f"{case['id']} · {case['name']} · {label} · RAM trống {available_ram_mib()} MiB", flush=True)
    trace, run = simulate(starter, case, protocol, label, policy_type, decision)
    temp = npz.with_suffix(".tmp")
    with ZipFile(temp, "w", compression=ZIP_DEFLATED, compresslevel=1) as archive:
        for field, values in trace.items():
            with archive.open(f"{field}.npy", "w", force_zip64=True) as entry:
                np.lib.format.write_array(entry, values, allow_pickle=False)
    temp.replace(npz)
    previous = dict(identity=identity, **run, sha256=digest(npz))
    save_json(sidecar, previous)
    gc.collect()
    return previous


def verify_pair(folder, off, other, decision, label):
    if off["initial_hash"] != other["initial_hash"]:
        raise ValueError("Reset khác trạng thái giữa các nhánh.")
    nominal = off["candidates"].get("v6")
    prefix = (decision if label == "on" else nominal)
    end = off["deadline"] if prefix is None else prefix["step"]
    if prefix and other["boundary_hash"] != decision["state_hash"]:
        raise ValueError("Không xác minh được trạng thái ở bước quyết định.")
    prefix_fields = ("observation", "timestamp_s", "continuous", "discrete",
                     "zone_occupancy", "score", "tank_k", "zone_air_k", "mass_k")
    off_file = folder / "off.npz"
    other_file = folder / f"{label}.npz"
    with (np.load(off_file) as left, np.load(other_file) as right,
          ZipFile(off_file) as left_zip, ZipFile(other_file) as right_zip):
        checksum = arrays_hash(left, left_zip, prefix_fields, end)
        if checksum != arrays_hash(right, right_zip, prefix_fields, end):
            raise ValueError(f"Tiền tố quan sát hoặc lệnh thật lệch ở nhánh {label}.")
        if any(not np.array_equal(left[k], right[k]) for k in ("timestamp_s", "zone_occupancy", "oat_k")):
            raise ValueError(f"Lịch, số người theo phòng hoặc thời tiết lệch ở nhánh {label}.")
        different = (np.any(left["continuous"] != right["continuous"], axis=1)
                     | np.any(left["discrete"] != right["discrete"], axis=1))
        where = np.flatnonzero(different)
        if (int(where[0]) if len(where) else None) != (prefix["step"] if prefix else None):
            raise ValueError("Lệnh thực khác lần đầu ngoài mốc đã khóa.")
        last = off["opening"]
        return dict(prefix_steps=end, prefix_sha256=checksum, initial_equal=True, occupancy_weather_equal=True,
                    changed_in_window=int(different[off["begin"]:last].sum()),
                    first_different_step=(int(where[0]) if len(where) else None))


def run_case(starter, output, protocol, provenance, case, policy_type):
    verify_inputs(starter, case, protocol)
    folder = output / case["id"]
    folder.mkdir(exist_ok=True)
    off = run_arm(folder, "off", provenance, starter, case, protocol, policy_type, None)
    decision = choose_candidate(case, off["candidates"])
    frozen = dict(decision=decision, candidates=off["candidates"])
    freeze_path = folder / "decision.json"
    if freeze_path.exists() and read_json(freeze_path) != frozen:
        raise ValueError("Quyết định thay đổi so với checkpoint.")
    save_json(freeze_path, frozen)
    on = run_arm(folder, "on", provenance, starter, case, protocol, policy_type, decision)
    checks = {"on": verify_pair(folder, off, on, decision, "on")}
    branches = {"on": on["sha256"], "off": off["sha256"]}
    if decision is not None and decision["kind"] == "v6":
        baseline = "on"
    elif "v6" in off["candidates"]:
        baseline = "v6"
        nominal = run_arm(folder, "v6", provenance, starter, case, protocol, policy_type, decision)
        checks["v6"] = verify_pair(folder, off, nominal, decision, "v6")
        branches["v6"] = nominal["sha256"]
    else:
        baseline = "off"
    save_json(folder / "pair.json", dict(case=case, **frozen, v6_arm=baseline, checks=checks,
                                        trace_sha256=branches, provenance=provenance))
    print(f"{case['id']} · đã xác minh {checks['on']['changed_in_window']} bước đổi lệnh", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True, help="Checkout starter-kit đã ghim commit")
    parser.add_argument("--output", type=Path, required=True, help="Thư mục trace và checkpoint")
    parser.add_argument("--case", action="append", help="Chạy một hoặc nhiều ID đã khóa")
    args = parser.parse_args()
    logging.getLogger().setLevel(logging.ERROR)
    protocol, manifest_hash = load_protocol()
    if args.case and set(args.case) - {case["id"] for case in protocol["cases"]}:
        parser.error("ID ca nằm ngoài manifest.")
    starter = args.starter.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(output).free < protocol["budget"]["trace_storage_mib"] * 2**20:
        raise OSError("Dung lượng trống thấp hơn mức dự trù trace đã khóa.")
    notebook = ROOT / protocol["v6"]["notebook"]
    if digest(notebook) != protocol["v6"]["sha256"]:
        raise ValueError("Notebook v6 lệch SHA-256 đã khóa.")
    if sha256((starter / "smart_buildings/training_set.yaml").read_bytes()).hexdigest() != protocol["training_set_sha256"]:
        raise ValueError("Tập train không khớp manifest.")
    provenance = dict(manifest_sha256=manifest_hash, starter_commit=protocol["starter_commit"],
                      notebook_sha256=digest(notebook), runner_sha256=digest(Path(__file__)),
                      python=platform.python_version(), platform=platform.platform(),
                      packages={key: version(key) for key in ("numpy", "scipy", "pandas", "numba", "gin-config",
                                                              "gymnasium", "protobuf", "threadpoolctl")})
    reduce_priority()
    policy_type = policy_with_switch(notebook_policy(notebook))
    with threadpool_limits(limits=1), chdir(starter):
        for case in protocol["cases"]:
            if args.case is None or case["id"] in args.case:
                run_case(starter, output, protocol, provenance, case, policy_type)


if __name__ == "__main__":
    main()
