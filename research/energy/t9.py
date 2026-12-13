"""Quỹ đạo M0 và các phản thực một đêm. Chỉ khởi tạo simulator trên Kaggle."""
from collections import deque
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import sys
import traceback

import numpy as np

from hvac.policies.v6_preflush.policy import V6Policy
from hvac.policies.v22_night_planner.policy import V22Policy

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "receipts"
STARTER = ROOT / "starter-kit"
CASES = tuple(f"building_train_{b}/{c}" for b, climates in (
    (1, "atlanta_2 denver_7"), (2, "atlanta_3 denver_8 singapore_1"),
    (5, "denver_3 fairbanks_5 phoenix_1"), (7, "atlanta_8 denver_5 fairbanks_7 phoenix_3"),
) for c in climates.split())
PARITY = "building_train_8/denver_6"
STARTS = tuple(156 + 288 * day for day in (0, 1, 2, 3, 4, 7))
FIELDS = ("score", "comfort", "energy", "carbon", "fan_kwh", "cooling_kwh", "gas_kwh",
          "flush_steps", "cold_block_steps", "heat_cmd_kwh", "cool_cmd_kwh", "ahu_off",
          "zone_min_k", "zone_mean_k", "zone_max_k", "mass_k", "oat_k", "observed_room_k", "reheat_kwh", "sau_oat_k")


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def command_bytes(action):
    return action["continuous_action"].tobytes() + action["discrete_action"].tobytes()


class Trajectory:
    def __init__(self, case, parity=False):
        if not Path("/kaggle/working").is_dir() or not sys.platform.startswith("linux"):
            raise RuntimeError("Chỉ chạy simulator trong notebook Kaggle CPU.")
        from smart_buildings import evaluate

        os.chdir(STARTER)
        config = STARTER / "smart_buildings/training_scenarios" / case / "config.gin"
        random.seed(1701)
        np.random.seed(1701)
        self.env = evaluate.load_hybrid_environment(config)
        self.env.metrics_path = None
        self.spec = self.env.action_spec()
        meta = evaluate.create_building_meta_data(self.env, config.parent)
        self.policy = V22Policy(meta, self.spec)
        self.reference = V6Policy(meta, self.spec) if parity else None
        self.validate = evaluate.validate_action
        self.env.building._occupancy._random_state.seed(72001)
        self.obs, _ = self.env.reset()
        stamp = self.env.building.current_timestamp
        if (stamp.dayofweek, stamp.hour, stamp.minute) != (6, 6, 0):
            raise ValueError(f"Ca không bắt đầu 06:00 Chủ nhật: {stamp}.")
        self.history = deque(maxlen=288)
        model = self.env.building.simulator
        return_temperature = model._calculate_return_water_temperature_from_reheat

        def capture_reheat(total_reheat_w, inlet_temperatures):
            self.reheat_kwh = max(0.0, total_reheat_w) / 12000
            return return_temperature(total_reheat_w, inlet_temperatures)

        model._calculate_return_water_temperature_from_reheat = capture_reheat
        original = self.env.get_reward_info_and_response

        def capture():
            self.measured = original()
            return self.measured

        self.env.get_reward_info_and_response = capture

    def step(self, measure=True):
        p = self.policy
        stamp = self.env.building.current_timestamp
        action = self.validate(p.get_action(self.obs), self.spec)
        raw = command_bytes(action)
        if self.reference:
            expected = self.reference.get_action(self.obs)
            if raw != command_bytes(expected) or self.reference.stats.get("guarded_steps"):
                raise ValueError(f"M0 khác v6 ở bước {p.k}.")
        if p.stats.get("guarded_steps"):
            raise ValueError(f"Policy dùng dự phòng ở bước {p.k}.")
        self.reheat_kwh = np.nan
        self.measured = None
        self.obs, reward, terminal, truncated, _ = self.env.step(action)
        if terminal or truncated or self.measured is None:
            raise ValueError(f"Thiếu bước mô phỏng ở {stamp}.")
        if not measure:
            return
        info, resp = self.measured
        parts = (-0.6 * resp.normalized_productivity_regret, 0.2 * resp.normalized_energy_cost,
                 0.2 * resp.normalized_carbon_emission)
        if not np.isclose(sum(parts), -reward, rtol=1e-6, atol=1e-8):
            raise ValueError(f"Điểm thành phần sai ở {stamp}.")
        ahus = info.air_handler_reward_infos.values()
        boilers = info.boiler_reward_infos.values()
        zones = [info.zone_reward_infos[k] for k in sorted(info.zone_reward_infos)]
        temperatures = [z.zone_air_temperature for z in zones]
        occ = np.array([z.average_occupancy for z in zones], dtype="<f8")
        g, supply, heat = p.applied[-1][:3]
        heat_cmd = float(heat.sum()) / 12000
        cool_cmd = float(np.maximum(g * (p.debug[0] - supply), 0).sum()) / 12000
        oat = p.flush_diagnostic["oat_k"]
        self.history.append((p.flush_diagnostic["ngày"], oat, heat_cmd, cool_cmd))
        actual = self.env.building.simulator._weather_controller.get_current_temp(stamp)
        data = (-reward, *parts, sum(a.blower_electrical_energy_rate for a in ahus)/12000,
                sum(abs(a.air_conditioning_electrical_energy_rate) for a in ahus)/12000,
                sum(b.natural_gas_heating_energy_rate for b in boilers)/12000,
                bool(p.flush_plans), p.cold_block, heat_cmd, cool_cmd,
                not np.any(action["discrete_action"][:p.na]), min(temperatures),
                np.mean(temperatures), max(temperatures), np.mean(p.mass), oat, np.mean(p.seen), self.reheat_kwh, actual)
        return data, raw, occ.tobytes()

    def features(self):
        p = self.policy
        stamp = self.env.building.current_timestamp
        hour, day = p._clock(self.obs)
        if (stamp.hour, stamp.minute) != (19, 0) or abs(hour - 19) > 1e-5 or day != stamp.dayofweek:
            raise ValueError(f"Đồng hồ 19:00 không khớp: {stamp}, {hour}, {day}.")
        room = p._zone_temperatures(self.obs)
        grid = np.asarray(p.meta["zone_map"])
        footprint = np.pad(grid != 2, 1)
        edges = sum(np.count_nonzero(np.diff(footprint, axis=ax)) for ax in (0, 1))
        history = list(self.history)
        today = [r for r in history if r[0] == day]
        result = dict(weekday=day, history_hours=p.k / 12, floor_m2=float((grid == 0).sum()*p.MAP_CELL_AREA),
                      perimeter_m=float(edges*np.sqrt(p.MAP_CELL_AREA)), room_min_k=float(room.min()),
                      room_mean_k=float(room.mean()), room_max_k=float(room.max()), mass_k=float(p.mass.mean()),
                      day_heat_cmd_kwh=sum(r[2] for r in today), day_cool_cmd_kwh=sum(r[3] for r in today))
        for lag in range(1, 25):
            end = len(history) - (lag-1)*12
            result[f"oat_lag_{lag:02}_k"] = float(np.mean([r[1] for r in history[end-12:end]])) if end >= 12 else None
        return result


def hourly_trace(x):
    hourly = np.asarray(x).reshape(-1, 12, len(FIELDS))
    trace = hourly.mean(axis=1)
    trace[:, :11] = hourly[:, :, :11].sum(axis=1)
    col = FIELDS.index("reheat_kwh")
    trace[:, col] = hourly[:, :, col].sum(axis=1)
    trace[:, 12] = hourly[:, :, 12].min(axis=1)
    trace[:, 14] = hourly[:, :, 14].max(axis=1)
    return trace


class Window:
    def __init__(self):
        self.rows = []
        self.actions = sha256()
        self.people = sha256()

    def add(self, step):
        row, action, occupancy = step
        self.rows.append(row)
        self.actions.update(action)
        self.people.update(occupancy)

    def finish(self):
        x = np.asarray(self.rows, dtype="<f8")
        if x.shape != (420, len(FIELDS)) or not np.isfinite(x).all():
            raise ValueError("Cửa sổ thiếu bước hoặc chứa số không hữu hạn.")
        labels = {}
        for j, name in enumerate(FIELDS[:11]):
            for suffix, segment in (("420", x), ("288", x[:288]), ("132", x[288:])):
                labels[f"{name}_{suffix}"] = float(segment[:, j].sum())
        labels.update(min_before_06_k=float(x[:132, 12].min()),
                      heat_04_09_cmd_kwh=float(x[108:168, 9].sum()),
                      reheat_04_09_kwh=float(x[108:168, FIELDS.index("reheat_kwh")].sum()),
                      gas_04_09_kwh=float(x[108:168, 6].sum()))
        trace = hourly_trace(x)
        return dict(labels=labels, trace=trace.tolist(), action_sha=self.actions.hexdigest(),
                    occupancy_sha=self.people.hexdigest(), score_sha=sha256(x[:, 0].tobytes()).hexdigest())


def fork_window(sim, level, path):
    # Đối lưu dùng np.random bên trong @njit. Numba khởi tạo lại RNG của
    # luồng con sau fork, độc lập với cả random và np.random của Python.
    from numba import _helperlib
    state = random.getstate()
    convection_state = _helperlib.rnd_get_state(_helperlib.rnd_get_np_state_ptr())
    pid = os.fork()
    if pid == 0:
        try:
            random.setstate(state)
            _helperlib.rnd_set_state(_helperlib.rnd_get_np_state_ptr(), convection_state)
            window = Window()
            for i in range(420):
                sim.policy.level = level if i < 132 else 0
                window.add(sim.step())
            save(path, window.finish())
        except BaseException as exc:
            save(path.with_suffix(".error"), {"reason": str(exc)})
            traceback.print_exc()
            os._exit(1)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    if os.waitstatus_to_exitcode(status):
        detail = path.with_suffix(".error")
        reason = detail.read_text(encoding="utf8") if detail.exists() else f"trạng thái {status}"
        raise RuntimeError(f"Nhánh M{level} thất bại ({path.name}): {reason}.")
    return json.loads(path.read_text(encoding="utf8"))


def run_case(case, check=False):
    sim = Trajectory(case)
    folder = RUN / case
    scratch = ROOT / "scratch" / case
    active = {}
    baseline = []
    replay = {}
    starts = STARTS[:1] if check else STARTS
    for i in range(STARTS[0]+420 if check else 2592):
        receipt = folder / f"night_{i}.json"
        if i in starts and (check or not receipt.exists()):
            features = sim.features()
            levels = (0,) if check else range(1, 6)
            branches = {str(m): fork_window(sim, m, scratch / f"M{m}.json") for m in levels}
            active[i] = Window(), features, branches
        elif i in starts:
            replay[i] = Window()
        step = sim.step()
        for start, previous in list(replay.items()):
            previous.add(step)
            if i + 1 == start + 420:
                old = json.loads((folder / f"night_{start}.json").read_text(encoding="utf8"))
                if previous.finish() != old["arms"]["0"]:
                    raise ValueError(f"Quỹ đạo chính lệch checkpoint tại {case}, bước {start}.")
                del replay[start]
        baseline.append(step[0])
        for start, (window, features, branches) in list(active.items()):
            window.add(step)
            if i+1 != start+420:
                continue
            base = window.finish()
            if any(b["occupancy_sha"] != base["occupancy_sha"] for b in branches.values()):
                raise ValueError(f"occupancy_sha khác ở {case}, bước {start}.")
            if check:
                if any(base[k] != branches["0"][k] for k in ("action_sha", "score_sha")):
                    different = [k for k in ("action_sha", "score_sha") if base[k] != branches["0"][k]]
                    raise ValueError(f"Nhánh M0 khác quỹ đạo chính ở {case}, bước {start}: {different}.")
                save(RUN / "fork_check.json", {k: base[k] for k in ("action_sha", "score_sha", "occupancy_sha")})
            else:
                branches["0"] = base
                save(folder / f"night_{start}.json", dict(case=case, start=start, features=features, arms=branches))
            del active[start]
    if not check:
        save(folder / "done.json", {"steps": 2592, "hourly": hourly_trace(baseline).tolist()})


def worker(task, case):
    if task in ("smoke", "parity"):
        sim = Trajectory(PARITY if task == "parity" else CASES[0], parity=task == "parity")
        steps = 576 if task == "parity" else 4
        for _ in range(steps):
            sim.step(measure=task == "smoke")
        save(RUN / f"{task}.json", dict(steps=steps))
    elif case in CASES:
        run_case(case, check=task == "fork")
    else:
        raise ValueError("Ca ngoài tập K1.")


if __name__ == "__main__":
    try:
        worker(*sys.argv[1:])
    except BaseException as exc:
        save(ROOT / "worker_errors" / f"{os.getpid()}.json", dict(reason=str(exc), task=sys.argv[1:]))
        raise
