"""Chạy simulator với seed người riêng và ghi dữ liệu từng phòng."""

import argparse
from contextlib import chdir
import hashlib
from pathlib import Path
import random
from tempfile import NamedTemporaryFile

import numpy as np

from .base_policy import ColdTankPolicy, ROOT, STARTER

OUTPUT = ROOT / "experiments/occupancy"
ZONE_FIELDS = ("zone_air_temperature_sensor", "supply_air_flowrate_setpoint",
               "supply_air_damper_percentage_command", "reheat_valve_percentage_command")
AHU_FIELDS = ("supply_air_temperature_sensor", "supply_air_flowrate_sensor",
              "outside_air_temperature_sensor", "supply_fan_run_command")


def sensor_columns(fields, measurement_names, normalizers, devices, names):
    indices, offsets, scales = [], [], []
    for device in devices:
        for name in names:
            field = f"{device}_{name}"
            norm = normalizers.get(measurement_names[field], {})
            indices.append(fields.index(field))
            offsets.append(norm.get("sample_mean", 0.0))
            scales.append(norm.get("sample_std", 1.0))
    shape = (len(devices), len(names))
    return tuple(np.asarray(values).reshape(shape) for values in (indices, offsets, scales))


def read_sensors(obs, columns):
    indices, offsets, scales = columns
    return obs[indices] * scales + offsets


def exterior_fraction(grid, coords):
    """Tỉ lệ cạnh chu vi phòng giáp ngoài hoặc cách ngoài một ô tường."""
    height, width = grid.shape
    boundary = exterior = 0
    room = set(map(tuple, coords))
    for r, c in room:
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if (nr, nc) in room:
                continue
            boundary += 1
            if not (0 <= nr < height and 0 <= nc < width) or grid[nr, nc] == 2:
                exterior += 1
            elif grid[nr, nc] == 1:
                rr, cc = nr + dr, nc + dc
                if not (0 <= rr < height and 0 <= cc < width) or grid[rr, cc] == 2:
                    exterior += 1
    return exterior / boundary


class RolloutLog:
    def __init__(self, env, meta, steps):
        from smart_buildings.smart_control.simulator.randomized_arrival_departure_occupancy import (
            OccupancyStateEnum,
        )

        self.work_state = OccupancyStateEnum.WORK
        sim = env.building.simulator
        self.occupancy = env.building._occupancy
        self.rooms = tuple(zone.zone_id for zone in env.building.zones)
        vavs = tuple(sim.hvac.get_vav_ids_for_zone(room) for room in self.rooms)
        if any(len(group) != 1 for group in vavs) or len({group[0] for group in vavs}) != len(vavs):
            raise ValueError("Cần một VAV riêng cho mỗi phòng để ghi đúng nhiệt và lưu lượng.")
        vav_ids = tuple(group[0] for group in vavs)
        devices = tuple(sim.hvac.vavs[vav_id] for vav_id in vav_ids)
        ahus = tuple(meta["ahu_zone_assignments"])
        zone_ahu = np.array([ahus.index(vav.air_handler.device_id()) for vav in devices])
        fields = meta["observation_field_names"]
        normalizers = meta["observation_normalization_metadata"]
        # AHU ghép dùng measurement_name có tiền tố ahu_N_. Simulator chỉ
        # chuẩn hóa khi khóa đó hiện diện, dù tên rút gọn có trong cấu hình.
        measurement_names = {field: measurement for (_, measurement), field in env._id_map.items()}
        self.zone_columns = sensor_columns(fields, measurement_names, normalizers, vav_ids, ZONE_FIELDS)
        ahu_devices = tuple(f"ahs_{ahu}" if f"ahs_{ahu}_{AHU_FIELDS[0]}" in fields else ahu for ahu in ahus)
        self.ahu_columns = sensor_columns(fields, measurement_names, normalizers, ahu_devices, AHU_FIELDS)
        self.count_index = fields.index("num_occupants")
        self.comfort_index = fields.index("comfort_mode_now")
        self.occupancy_norm = env.occupancy_normalization_constant
        self.previous_total = None
        self.step = None
        self.interval_start = None
        self.delivered = np.zeros((len(self.rooms), 3), dtype=np.float32)
        for index, vav in enumerate(devices):
            self.capture_coil(vav, index)

        room_coords = [sim.building.room_dict[room] for room in self.rooms]
        grid = meta["zone_map"]
        if grid is None or grid.shape != sim.building.temp.shape:
            raise ValueError("Bản đồ vùng không khớp lưới simulator.")
        self.data = {
            "room_ids": np.array(self.rooms), "ahu_ids": np.array(ahus), "room_ahu": zone_ahu,
            "room_area_m2": np.array([len(coords) * (sim.building.cv_size_cm / 100) ** 2
                                      for coords in room_coords], dtype=np.float32),
            "room_exterior_fraction": np.array([exterior_fraction(grid, coords) for coords in room_coords],
                                               dtype=np.float32),
            "zone_sensor_names": np.array(ZONE_FIELDS), "ahu_sensor_names": np.array(AHU_FIELDS),
            "observation_names": np.array(fields), "observations": np.empty((steps, len(fields)), np.float32),
            "zone_sensors": np.empty((steps, len(self.rooms), len(ZONE_FIELDS)), np.float32),
            "ahu_sensors": np.empty((steps, len(ahus), len(AHU_FIELDS)), np.float32),
            "previous_hvac_names": np.array(("airflow_m3_s", "reheat_w", "supply_air_k")),
            "previous_hvac": np.zeros((steps, len(self.rooms), 3), np.float32),
            "minute_of_day": np.empty(steps, np.int16), "comfort_mode_now": np.empty(steps, bool),
            "num_occupants": np.empty(steps, np.int32), "occupant_delta": np.empty(steps, np.int32),
            "labels": np.empty((steps, len(self.rooms)), np.uint8),
            "reward": np.empty(steps, np.float64),
        }

    def capture_coil(self, vav, index):
        compute = vav.compute_reheat_energy_rate

        def capture(supply_air_temp, input_water_temp):
            reheat = compute(supply_air_temp, input_water_temp)
            flow = vav.flow_rate_demand
            self.delivered[index] = flow, reheat if flow > 0 else 0.0, supply_air_temp
            return reheat

        vav.compute_reheat_energy_rate = capture

    def observe(self, step, obs, timestamp):
        self.step = step
        self.interval_start = timestamp
        timestamp = timestamp if timestamp.tz is None else timestamp.tz_convert(self.occupancy.time_zone)
        total = round(float(obs[self.count_index]) * (self.occupancy_norm + 1) + self.occupancy_norm)
        self.data["observations"][step] = obs
        self.data["zone_sensors"][step] = read_sensors(obs, self.zone_columns)
        self.data["ahu_sensors"][step] = read_sensors(obs, self.ahu_columns)
        self.data["previous_hvac"][step] = self.delivered
        self.data["minute_of_day"][step] = timestamp.hour * 60 + timestamp.minute
        self.data["comfort_mode_now"][step] = obs[self.comfort_index] > 0.5
        self.data["num_occupants"][step] = total
        self.data["occupant_delta"][step] = 0 if self.previous_total is None else total - self.previous_total
        self.previous_total = total

    def label(self, interval_end):
        # Observation đã đọc số người của khoảng vừa mô phỏng. Reward sẽ đọc
        # khoảng kế tiếp và có thể đổi trạng thái người trước khi step() trả về.
        if self.occupancy._occupancy_cache_key != (self.interval_start, interval_end):
            raise ValueError("Khoảng thời gian của nhãn không khớp bước mô phỏng.")
        occupancy = self.occupancy._zone_occupants
        counts = [sum(person._occupancy_state == self.work_state for person in occupancy[room])
                  for room in self.rooms]
        if max(counts) > 2:
            raise ValueError("Phát hiện phòng có hơn hai người.")
        self.data["labels"][self.step] = counts


def run_rollout(config, occ_seed, steps=2016, *, record=True, policy_type=ColdTankPolicy):
    from smart_buildings import evaluate

    if not 0 <= occ_seed < 2**32 or occ_seed == 17321:
        raise ValueError("Seed người không hợp lệ hoặc trùng seed công khai.")
    if steps < 1:
        raise ValueError("Cần ít nhất một bước mô phỏng.")
    config = Path(config).resolve(strict=True)
    random.seed(1701)
    np.random.seed(1701)
    trace = hashlib.sha256()
    total_reward = 0.0
    with chdir(STARTER):
        env = evaluate.load_hybrid_environment(config)
        env.metrics_path = None
        env._occupancy_normalization_constant = 125.0
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, config.parent)
        policy = policy_type(meta, spec)
        env.building._occupancy._random_state.seed(occ_seed)
        obs, _ = env.reset()
        log = RolloutLog(env, meta, steps) if record else None
        if log is not None:
            calculate_reward = env.get_reward_info_and_response

            def reward_with_labels():
                log.label(env.building.current_timestamp)
                return calculate_reward()

            env.get_reward_info_and_response = reward_with_labels
        start = env.building.current_timestamp
        trace.update(obs.tobytes())
        for step in range(steps):
            if log is not None:
                log.observe(step, obs, env.building.current_timestamp)
            action = evaluate.validate_action(policy.get_action(obs), spec)
            obs, reward, terminal, truncated, _ = env.step(action)
            if not np.isfinite(reward) or ((terminal or truncated) and step + 1 != steps):
                raise ValueError(f"Lượt mô phỏng lỗi tại bước {step + 1}.")
            if log is not None:
                log.data["reward"][step] = reward
            for values in action.values():
                trace.update(values.tobytes())
            trace.update(obs.tobytes())
            trace.update(np.float64(reward).tobytes())
            total_reward += float(reward)
        if (env.building.current_timestamp - start).total_seconds() != 300 * steps:
            raise ValueError("Thời gian mô phỏng không khớp số bước.")
    data = {"steps": steps, "occ_seed": occ_seed, "config": str(config), "start_time": str(start),
            "total_reward": total_reward, "trajectory_sha256": trace.hexdigest()}
    if log is not None:
        data.update(log.data)
    if any(not np.isfinite(value).all() for value in data.values()
           if isinstance(value, np.ndarray) and value.dtype.kind == "f"):
        raise ValueError("Dữ liệu lượt chạy có NaN hoặc vô cực.")
    return data


def save_rollout(path, data):
    path = Path(path).resolve()
    if not path.is_relative_to(OUTPUT) or path.suffix != ".npz":
        raise ValueError("Đường dẫn .npz phải nằm trong experiments/occupancy.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
        temp = Path(stream.name)
    try:
        with temp.open("wb") as stream:
            np.savez_compressed(stream, **data)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--occ-seed", type=int, required=True)
    parser.add_argument("--steps", type=int, default=2016)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run_rollout(args.config, args.occ_seed, args.steps)
    save_rollout(args.output, result)
    print(f"Đã ghi {args.steps} bước trên {len(result['room_ids'])} phòng vào {args.output}.")
