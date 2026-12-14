"""Quỹ đạo v6 và các phản thực một đêm. Chỉ khởi tạo simulator trên Kaggle."""
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import sys
import traceback

import numpy as np

from hvac.policies.v6_preflush.policy import V6Policy
from research.energy.t13_policy import T13Policy

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "receipts"
STARTER = ROOT / "starter-kit"
CASES = tuple(f"building_train_{b}/{c}" for b, climates in (
    (1, "atlanta_2 denver_7"), (2, "atlanta_3"),
    (5, "denver_3 fairbanks_5 phoenix_1"), (7, "denver_5 phoenix_3"),
) for c in climates.split())
PARITY = "building_train_8/denver_6"
STARTS = tuple(156 + 288 * day for day in (0, 1, 2, 3, 4, 7))
FIELDS = ("score", "comfort", "energy", "carbon", "fan_kwh", "cooling_kwh", "gas_kwh")


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def command_bytes(action):
    return action["continuous_action"].tobytes() + action["discrete_action"].tobytes()


class Trajectory:
    def __init__(self, case, parity=False, control=False):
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
        if control:
            from controller import SubmissionPolicy
            self.policy = SubmissionPolicy(meta, self.spec)
        else:
            self.policy = T13Policy(meta, self.spec)
        self.control = control
        self.reference = V6Policy(meta, self.spec) if parity else None
        self.validate = evaluate.validate_action
        self.env.building._occupancy._random_state.seed(72001)
        self.obs, _ = self.env.reset()
        stamp = self.env.building.current_timestamp
        if (stamp.dayofweek, stamp.hour, stamp.minute) != (6, 6, 0):
            raise ValueError(f"Ca không bắt đầu 06:00 Chủ nhật: {stamp}.")
        if parity:
            return
        # Chỉ đo trong bộ ghi kết quả. Không đưa các số đo vào policy nhân quả.
        self.thermal = {}
        system = self.env.building.simulator._hvac.air_handler
        for ahu in getattr(system, "ahus", [system]):
            compute = ahu.compute_thermal_energy_rate

            def meter(*args, fn=compute, key=ahu.device_id(), **kwargs):
                watts = fn(*args, **kwargs)
                self.thermal[key] = abs(watts)
                return watts

            ahu.compute_thermal_energy_rate = meter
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
                raise ValueError(f"N0 khác v6 ở bước {p.k}.")
        if p.stats.get("guarded_steps"):
            raise ValueError(f"Policy dùng dự phòng ở bước {p.k}.")
        if measure:
            self.thermal.clear()
        self.measured = None
        if not measure:
            self.obs, _, terminal, truncated, _ = self.env.step(action)
        else:
            self.obs, reward, terminal, truncated, _ = self.env.step(action)
        if terminal or truncated or (measure and self.measured is None):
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
        occ = np.array([z.average_occupancy for z in zones], dtype="<f8")
        data = (-reward, *parts, sum(a.blower_electrical_energy_rate for a in ahus)/12000,
                sum(abs(a.air_conditioning_electrical_energy_rate) for a in ahus)/12000,
                sum(b.natural_gas_heating_energy_rate for b in boilers)/12000)
        if self.control:
            return data, raw, occ.tobytes(), None, None
        keys = [z.replace("VAV_", "room_") for z in p.zones]
        if set(keys) != set(info.zone_reward_infos):
            raise ValueError("Danh sách phòng đo nhiệt không khớp VAV.")
        rooms = [info.zone_reward_infos[key] for key in keys]
        temps = np.array([z.zone_air_temperature for z in rooms])
        flows = np.array([z.air_flow_rate for z in rooms])
        thermal = np.zeros(p.nz)
        for ahu, group in zip(p.ahus, p.members):
            total = flows[group].sum()
            if total > 0:
                thermal[group] = self.thermal[ahu] * flows[group] / total / 12000
        if not np.isfinite(temps).all() or not np.isfinite(flows).all():
            raise ValueError(f"Nhiệt độ hoặc lưu lượng không hữu hạn ở {stamp}.")
        if not np.isclose(thermal.sum(), data[5]*p.COOLING_COP, rtol=1e-5, atol=1e-8):
            raise ValueError(f"Phân bổ nhiệt lạnh không khớp công tơ ở {stamp}.")
        return data, raw, occ.tobytes(), temps, thermal


class Window:
    def __init__(self):
        self.rows = []
        self.actions = sha256()
        self.people = sha256()

    def add(self, step):
        row, action, occupancy, temp, load = step
        i = len(self.rows)
        if i == 0:
            self.minimum = temp.copy()
            self.actual = np.zeros_like(load)
        if i < 132:
            self.minimum = np.minimum(self.minimum, temp)
        elif i < 288:
            self.actual += load
        self.rows.append(row)
        self.actions.update(action)
        self.people.update(occupancy)

    def finish(self):
        x = np.asarray(self.rows, dtype="<f8")
        if x.shape != (420, len(FIELDS)) or not np.isfinite(x).all():
            raise ValueError("Cửa sổ thiếu bước hoặc chứa số không hữu hạn.")
        labels = {}
        for j, name in enumerate(FIELDS):
            for suffix, segment in (("420", x), ("288", x[:288]), ("132", x[288:])):
                labels[f"{name}_{suffix}"] = float(segment[:, j].sum())
        return dict(labels=labels, min_k=self.minimum.tolist(), actual_kwh=self.actual.tolist(),
                    action_sha=self.actions.hexdigest(), occupancy_sha=self.people.hexdigest(),
                    score_sha=sha256(x[:, 0].tobytes()).hexdigest())


def evaluate_arm(sim, level, truth):
    p = sim.policy
    p.branch = f"N{level}"
    if level == 5:
        p.set_oracle(truth)
    window = Window()
    for i in range(420):
        if i == (252 if level == 4 else 132):
            p.branch = "N0"
        window.add(sim.step())
        if i == 0:
            forecast = p.forecast.tolist()
        if i == 251:
            stored, selected = p.stored.tolist(), p.selected.tolist()
    return dict(**window.finish(), forecast_kwh=forecast, stored_kwh=stored,
                    selected=selected, fallbacks=p.fallbacks)


def fork_window(sim, level, path, truth=None):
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
            save(path, evaluate_arm(sim, level, truth))
        except BaseException as exc:
            save(path.with_suffix(".error"), {"reason": str(exc)})
            traceback.print_exc()
            os._exit(1)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    if os.waitstatus_to_exitcode(status):
        detail = path.with_suffix(".error")
        reason = detail.read_text(encoding="utf8") if detail.exists() else f"trạng thái {status}"
        raise RuntimeError(f"Nhánh N{level} thất bại ({path.name}): {reason}.")
    return json.loads(path.read_text(encoding="utf8"))



@lru_cache
def reference():
    return json.loads((ROOT/"t13_reference.json").read_text(encoding="utf8"))


def verify_t9(case, start, level, arm):
    old = reference()["scores"][case][str(start)][str(level)]
    score = arm["labels"]["score_288"]
    if not np.isclose(score, old, rtol=1e-6, atol=0):
        raise ValueError(f"Dừng nối T9 tại {case}, bước {start}, N{level}={score}, "
                         f"M{3*level}={old}. Kiểm tra seed, RNG đối lưu, mã và thư viện.")


def verify_night(case, start, arms):
    if set(arms) != set("012345") or len({a["occupancy_sha"] for a in arms.values()}) != 1:
        raise ValueError(f"Thiếu nhánh hoặc lệch occupancy_sha ở {case}, bước {start}.")
    for level in (0, 1):
        verify_t9(case, start, level, arms[str(level)])


def run_case(case, check=False):
    sim = Trajectory(case)
    folder = RUN / case
    scratch = ROOT / "scratch" / case
    active = {}
    people = sha256()
    rows = []
    for i in range(576 if check else 2592):
        if i in (STARTS[:1] if check else STARTS):
            stamp = sim.env.building.current_timestamp
            if (stamp.hour, stamp.minute) != (19, 0):
                raise ValueError(f"Rẽ nhánh sai giờ tại {stamp}.")
            hour, day = sim.policy._clock(sim.obs)
            if abs(hour - 19) > 1e-5 or day != stamp.dayofweek:
                raise ValueError(f"Đồng hồ quan sát lệch lúc {stamp}.")
            receipt = folder/f"night_{i}.json"
            if not check and receipt.exists():
                arms = json.loads(receipt.read_text(encoding="utf8"))["arms"]
                verify_night(case, i, arms)
            else:
                arms = {}
                for level in range(1 if check else 6):
                    truth = arms["0"]["actual_kwh"] if level == 5 else None
                    arm = fork_window(sim, level, scratch/f"N{level}.json", truth)
                    if level <= 1:
                        verify_t9(case, i, level, arm)
                    arms[str(level)] = arm
                if not check:
                    verify_night(case, i, arms)
            active[i] = Window(), arms, receipt
        step = sim.step()
        rows.append(step[0])
        people.update(step[2])
        for start, (window, arms, receipt) in list(active.items()):
            window.add(step)
            if i+1 != start+420:
                continue
            base = window.finish()
            mismatch = [k for k, v in base.items() if v != arms["0"][k]]
            if mismatch:
                raise ValueError(f"N0 lệch quỹ đạo chính ở {case}, bước {start}, các trường {mismatch}.")
            if check:
                save(RUN/"fork_check.json", {k:v for k,v in base.items() if k.endswith("_sha")})
            elif not receipt.exists():
                save(receipt, dict(case=case, start=start, zones=sim.policy.zones, arms=arms))
            del active[start]
    if not check:
        save(folder/"v6.json", summary(rows, people))


def summary(rows, people):
    x = np.asarray(rows)
    if x.shape != (2592, len(FIELDS)) or not np.isfinite(x).all():
        raise ValueError("Dữ liệu vòng kín bị thiếu hoặc không hữu hạn.")
    return dict(steps=len(rows), occupancy_sha=people.hexdigest(), totals=dict(zip(FIELDS, x.sum(axis=0).tolist())))


def control_case(case):
    folder = RUN/case
    v6 = json.loads((folder/"v6.json").read_text())
    sim = Trajectory(case, control=True)
    people = sha256()
    rows = []
    for _ in range(2592):
        step = sim.step()
        rows.append(step[0])
        people.update(step[2])
    control = summary(rows, people)
    if control["occupancy_sha"] != v6["occupancy_sha"]:
        raise ValueError(f"v23c lệch lịch người của v6 ở {case}.")
    save(folder/"done.json", dict(v6=v6, v23c=control))


def worker(task, case):
    if task in ("smoke", "parity"):
        sim = Trajectory(PARITY if task == "parity" else CASES[0], parity=task == "parity")
        steps = 576 if task == "parity" else 4
        for _ in range(steps):
            sim.step(measure=task == "smoke")
        save(RUN / f"{task}.json", dict(steps=steps))
    elif task == "control" and case in CASES:
        control_case(case)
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



