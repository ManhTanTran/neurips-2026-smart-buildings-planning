"""Đo cửa sổ phản thực T11. Chỉ khởi tạo môi trường thật trên Kaggle."""
import time
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import sys
import traceback

import numpy as np

from hvac.policies.v6_preflush.policy import V6Policy
from research.t11_lookahead.t11_policy import DAY, MORNING, T11Policy

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "receipts"
STARTER = ROOT / "starter-kit"
CASES = tuple(f"building_train_{b}/{c}" for b, climates in (
    (1, "atlanta_2 fairbanks_1"), (2, "atlanta_3 fairbanks_2 singapore_1"),
    (5, "denver_3 phoenix_1"), (7, "denver_5 fairbanks_7 phoenix_3 singapore_6"),
) for c in climates.split()) + ("building_1015/minneapolis_2",)
FIELDS = ("score", "comfort", "energy", "carbon", "fan_kwh", "cooling_kwh", "gas_kwh")
TOTAL = 1728
# 06:00 trừ lead tối đa 2,994886 giờ và S-60 vẫn sau 02:00.
EARLY = min(2, int(6 - V6Policy.LEAD_MAX_HOURS - 1))
POINTS = {216 + 288*d + 12*h: (d, h) for d in range(4) for h in (EARLY, 8, 11, 14, 16)}


def running(p):
    return p.arm if p.k < p.until and p.arm.endswith("-3") else ""


def options(hour, active=""):
    if active and hour == 16:
        return options(16) + ("V6",)
    if hour == EARLY:
        return MORNING
    return tuple(a for a in DAY if hour != 16 or not a.endswith("-3"))


def bounds(start):
    day, _ = POINTS[start]
    end = 216 + (day+1)*288 + 9*12
    return end, min(end, next((s for s in POINTS if s > start), TOTAL))


def apply(sim, start, arm):
    hour = POINTS[start][1]
    if hour == 16 and running(sim.policy):
        if arm == "P0":
            return
        if arm == "Z":
            sim.policy.noise_until = start + 12
            return
        if arm == "V6":
            arm = "P0"
    duration = 6-hour if hour == EARLY else 3 if arm.endswith("-3") else 1
    sim.policy.intervene(arm, start + duration*12)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def command_bytes(action):
    return action["continuous_action"].tobytes() + action["discrete_action"].tobytes()


class Trajectory:
    def __init__(self, case, parity=False, baseline=False):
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
        self.policy = (V6Policy if baseline else T11Policy)(meta, self.spec)
        self.reference = V6Policy(meta, self.spec) if parity else None
        self.validate = evaluate.validate_action
        self.env.building._occupancy._random_state.seed(72001)
        self.obs, _ = self.env.reset()
        stamp = self.env.building.current_timestamp
        if (stamp.dayofweek, stamp.hour, stamp.minute) != (6, 6, 0):
            raise ValueError(f"Ca không bắt đầu 06:00 Chủ nhật: {stamp}.")
        if self.policy.day_start != 6:
            raise ValueError("Giờ bắt đầu khác 06:00.")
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
                raise ValueError(f"P0 khác v6 ở bước {p.k}.")
        if p.stats.get("guarded_steps"):
            raise ValueError(f"Policy dùng dự phòng ở bước {p.k}.")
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
        self.heat_w = float(heat.sum())
        self.cool_w = float(np.maximum(g * (p.debug[0] - supply), 0).sum())
        actual = self.env.building.simulator._weather_controller.get_current_temp(stamp)
        data = (-reward, *parts, sum(a.blower_electrical_energy_rate for a in ahus)/12000,
                sum(abs(a.air_conditioning_electrical_energy_rate) for a in ahus)/12000,
                sum(b.natural_gas_heating_energy_rate for b in boilers)/12000,
                np.mean(temperatures), np.mean(p.mass), actual)
        return data, raw, occ.tobytes()

    def features(self):
        p = self.policy
        hour, day = p._clock(self.obs)
        weekday, expected = POINTS[p.k]
        if day != weekday or abs(hour - expected) > 1e-5:
            raise ValueError(f"Đồng hồ quan sát sai ở bước {p.k}: {day}, {hour}.")
        room = p._zone_temperatures(self.obs)
        outside = np.array([p._kelvin(self.obs[c], "outside_air_temperature_sensor", np.nan)
                            for c in p.outside_col])
        history = list(p._flush_oat)
        result = dict(hour=expected, weekday=day, history_hours=len(history)/12,
                      oat_k=float(outside[p.zone_ahu].mean()), oat_24h_k=float(np.mean(history)),
                      room_min_k=float(room.min()), room_mean_k=float(room.mean()),
                      room_max_k=float(room.max()), mass_k=float(p.mass.mean()),
                      occupants=float(self.obs[p.count_col]), floor_m2=float(p.area.sum()),
                      heat_cmd_w=self.heat_w, cool_cmd_w=self.cool_w, lead_scale=p.lead_scale)
        for lag in range(1, 25):
            end = len(history) - (lag-1)*12
            result[f"oat_lag_{lag:02}_k"] = float(np.mean(history[end-12:end])) if end >= 12 else None
        return result


def collect(sim, start, end, prefix_end):
    actions, people, prefix = sha256(), sha256(), sha256()
    suffix = sha256()
    rows = []
    for step in range(start, end):
        data, command, occupancy = sim.step()
        rows.append(data)
        actions.update(command)
        people.update(occupancy)
        if step < prefix_end:
            prefix.update(command)
        else:
            suffix.update(command)
    x = np.asarray(rows, dtype="<f8")
    if x.shape != (end-start, len(FIELDS)+3) or not np.isfinite(x).all():
        raise ValueError("Thiếu dữ liệu hoặc có giá trị không hữu hạn.")
    labels = dict(zip(FIELDS, x[:, :len(FIELDS)].sum(axis=0).tolist()))
    labels.update(end_room_k=float(x[-1, -3]), end_mass_k=float(x[-1, -2]))
    return dict(labels=labels, action_sha=actions.hexdigest(), prefix_sha=prefix.hexdigest(),
                suffix_sha=suffix.hexdigest(),
                occupancy_sha=people.hexdigest(), score_sha=sha256(x[:, 0].tobytes()).hexdigest(),
                sau_oat=x[:, -1].reshape(-1, 12).mean(axis=1).tolist())


def child_window(sim, start, arm, path, restore):
    try:
        restore()
        apply(sim, start, arm)
        save(path, collect(sim, start, *bounds(start)))
    except BaseException as exc:
        save(path.with_suffix(".error"), {"reason": str(exc)})
        traceback.print_exc()
        os._exit(1)
    os._exit(0)


def fork_window(sim, start, arm, path):
    from numba import _helperlib
    state = random.getstate()
    convection = _helperlib.rnd_get_state(_helperlib.rnd_get_np_state_ptr())

    def restore():
        random.setstate(state)
        _helperlib.rnd_set_state(_helperlib.rnd_get_np_state_ptr(), convection)

    pid = os.fork()
    if pid == 0:
        child_window(sim, start, arm, path, restore)
    _, status = os.waitpid(pid, 0)
    return read_child(path, os.waitstatus_to_exitcode(status))


def read_child(path, code):
    if code:
        detail = path.with_suffix(".error")
        reason = detail.read_text(encoding="utf8") if detail.exists() else f"mã thoát {code}"
        raise RuntimeError(f"Nhánh {path.stem} thất bại: {reason}")
    return read(path)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def choose(arms):
    if len({a["occupancy_sha"] for a in arms.values()}) != 1:
        raise ValueError("occupancy_sha không trùng giữa các nhánh.")
    base = arms["P0"]
    score = base["labels"]["score"]
    threshold = max(.001 * score, abs(arms["Z"]["labels"]["score"] - score))
    eligible = [a for a, r in arms.items() if a != "Z" and r["action_sha"] != base["action_sha"]
                and score - r["labels"]["score"] > threshold]
    return min(eligible, key=lambda a: arms[a]["labels"]["score"], default="P0")


def totals(rows):
    x = np.asarray(rows, dtype=float)
    if len(x) != TOTAL or not np.isfinite(x).all():
        raise ValueError("Quỹ đạo ca không đủ dữ liệu.")
    # Ngày lịch thứ Hai đến hết thứ Năm, sau đó đến 06:00 thứ Bảy.
    return {period+"_"+field: float(segment[:, j].sum())
            for period, segment in (("total", x), ("sun", x[:216]), ("mon_thu", x[216:1368]),
                                    ("recovery", x[1368:]), ("fri", x[1368:1656]), ("sat", x[1656:]))
            for j, field in enumerate(FIELDS[:4])}


def baseline(case):
    sim = Trajectory(case, baseline=True)
    actions = sha256()
    rows = []
    for i in range(TOTAL):
        data, raw, _ = sim.step()
        rows.append(data)
        if i < min(POINTS):
            actions.update(raw)
    save(RUN/case/"baseline.json", dict(totals=totals(rows), initial_sha=actions.hexdigest()))


def check_fork(case):
    sim = Trajectory(case, parity=True)
    start = min(POINTS)
    for _ in range(start):
        sim.step()
    child = fork_window(sim, start, "P0", ROOT/"scratch"/"check.json")
    base = collect(sim, start, *bounds(start))
    keys = ("action_sha", "score_sha", "occupancy_sha")
    errors = [k for k in keys if child[k] != base[k]]
    if errors:
        raise ValueError(f"Fork P0 khác nền ở {errors}.")
    save(RUN/"fork.json", {k: base[k] for k in keys})


def run_case(case):
    folder = RUN / case
    base = read(folder/"baseline.json")
    sim = Trajectory(case)
    expected = base["initial_sha"]
    actions = sha256()
    rows = []
    previous = None
    last_end = bounds(max(POINTS))[0]
    for i in range(TOTAL):
        if i in POINTS:
            if actions.hexdigest() != expected:
                raise ValueError(f"SHA-256 lệnh phát lại sai ở {case}, bước {i}.")
            actions = sha256()
            active = running(sim.policy)
            features = dict(sim.features(), lenh_dang_chay=active)
            choices = options(POINTS[i][1], active)
            receipt = folder / f"point_{i:04}.json"
            if receipt.exists():
                old = read(receipt)
                arms = old["arms"]
                if (old["features"] != features or tuple(arms) != choices
                        or old["chosen"] != choose(arms) or old["start"] != i):
                    raise ValueError(f"Biên nhận lệch khi phát lại {receipt}.")
            else:
                begin = time.monotonic()
                arms = {a: fork_window(sim, i, a, ROOT/"scratch"/case/f"{i}_{a}.json") for a in choices}
            chosen = choose(arms)
            if active and arms["P0"]["action_sha"] != previous["suffix_sha"]:
                raise ValueError("P0 lúc 16:00 lệch phần còn lại của nhánh 14:00.")
            if not receipt.exists():
                save(receipt, dict(start=i, features=features, arms=arms, chosen=chosen,
                                   seconds=time.monotonic()-begin))
            previous = arms[chosen]
            expected = previous["prefix_sha"]
            apply(sim, i, chosen)
        data, raw, _ = sim.step()
        rows.append(data)
        # Nhánh cuối chỉ chấm đến 09:00 thứ Sáu.
        if i < last_end:
            actions.update(raw)
    if actions.hexdigest() != expected:
        raise ValueError("SHA-256 lệnh nhánh cuối không khớp.")
    save(folder/"done.json", dict(baseline=base["totals"], oracle=totals(rows), steps=TOTAL))


def worker(task, case):
    if case not in CASES:
        raise ValueError("Ca ngoài tập T11.")
    if task in ("smoke", "parity"):
        sim = Trajectory(case, parity=task == "parity")
        steps = 576 if task == "parity" else 4
        for _ in range(steps):
            sim.step(measure=task == "smoke")
        save(RUN / f"{task}.json", dict(steps=steps))
    else:
        {"fork": check_fork, "baseline": baseline, "case": run_case}[task](case)


if __name__ == "__main__":
    try:
        worker(*sys.argv[1:])
    except BaseException as exc:
        save(ROOT / "worker_errors" / f"{os.getpid()}.json", dict(reason=str(exc), task=sys.argv[1:]))
        raise
