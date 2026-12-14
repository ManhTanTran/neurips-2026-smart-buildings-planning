"""Giao thức T11 phòng trống. Chỉ worker Kaggle mới được nạp bộ mô phỏng."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from hvac.policies.t11_occupancy.policy import T11OccupancyPolicy, V6Policy

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path("/kaggle/working")
PREFIX = "t11_occupancy"
# Các tòa tổng hợp của T6. Không dùng nhóm K2 để dành của T10.
BUILDINGS = (1027, 1025, 1005, 1008, 1012, 1010, 1018, 1014)
SEED = 74111
STEPS = 6 * 288
FIRST = 288 + 7 * 12      # Thứ Hai 13h
STOP = 4 * 288 + 13 * 12  # Thứ Năm 19h
TAIL = FIRST + 4 * 288    # Thứ Sáu 13h
COMPONENTS = ("score", "comfort", "energy", "carbon")
POWER = ("fan_w", "cooling_w", "pump_w", "gas_w")
DIAGNOSTICS = ("vacant", "base_hits", "base_errors", "extra_hits", "extra_errors",
               "relaxed", "relaxed_errors", "relaxed_steps", "few_people_comfort")


def require_kaggle():
    if sys.platform != "linux" or not OUTPUT.is_dir():
        raise RuntimeError("Chỉ cho phép chạy mô phỏng trong notebook Kaggle.")


def command_digest(action):
    return sha256(action["continuous_action"].tobytes() +
                  action["discrete_action"].tobytes()).hexdigest()


class Control(V6Policy):
    """A chạy v6 nguyên bản, đối chiếu thêm T11 tắt trên cùng quan sát."""

    def __init__(self, meta, spec):
        super().__init__(meta, spec)
        self.shadow = T11OccupancyPolicy(meta, spec)
        self.shadow.active = False

    def get_action(self, obs):
        action = super().get_action(obs)
        if self.k <= 576:
            other = self.shadow._decide(obs)
            if command_digest(action) != command_digest(other) or self.shadow.sense_dead:
                raise ValueError(f"T11 tắt khác v6 tại bước {self.k}.")
        return action


class Treatment(T11OccupancyPolicy):
    """B không can thiệp sau chiều thứ Năm để đo hồi phục."""

    def get_action(self, obs):
        self.active = FIRST <= self.k < STOP
        return super().get_action(obs)


class Recorder:
    def __init__(self):
        self.people_sha = sha256()
        self.commands = []
        self.rows = []
        self.thermal = []

    def __call__(self, env, p, stamp, action, info, resp):
        step = len(self.rows)
        if (stamp.dayofweek * 288 + stamp.hour * 12 + stamp.minute // 5) != (6 * 288 + 72 + step) % 2016:
            raise ValueError(f"Sai mốc Chủ nhật 06h hoặc bước 5 phút ở {stamp}.")
        if p.stats.get("guarded_steps") or p.sense_dead or p.k != step + 1:
            raise ValueError(f"Lỗi bộ điều khiển ở bước {step}.")
        labels = info.zone_reward_infos
        keys = [z.replace("VAV_", "room_") for z in p.zones]
        if len(labels) != p.nz or any(k not in labels for k in keys):
            raise ValueError("Không khớp mã phòng trong reward.")
        people = np.asarray([labels[k].average_occupancy for k in keys], dtype="<f8")
        self.people_sha.update(people.tobytes())
        self.commands.append(command_digest(action))
        occupied = people > 0
        total = people.sum()
        if not np.isclose(total, resp.total_occupancy):
            raise ValueError("Tổng người không khớp reward.")
        # Chỉ dùng cho báo cáo, không đưa nhiệt độ thực hoặc nhãn người vào policy.
        if step in (TAIL - 1, STEPS - 1):
            tank = env.building.simulator.hvac.hot_water_system.supply_water_temperature_sensor
            self.thermal.append([float(tank), *(labels[k].zone_air_temperature for k in keys)])
        window = FIRST <= step < STOP and 13 <= stamp.hour < 19
        eligible = window and total > 0
        base = p.released & eligible
        extra = getattr(p, "extra", False) & eligible
        relaxed = getattr(p, "relaxed", np.zeros(p.nz, dtype=bool))
        if relaxed.any() and (not window or p.count_1 < 5 or np.any(relaxed & p.released)
                              or not np.all(p.extra[relaxed])):
            raise ValueError("Nới sai phòng hoặc ngoài thời gian can thiệp.")
        comfort = -0.6 * resp.normalized_productivity_regret
        self.rows.append((np.sum(~occupied & eligible), np.sum(base & ~occupied),
                          np.sum(base & occupied), np.sum(extra & ~occupied),
                          np.sum(extra & occupied), relaxed.sum(), np.sum(relaxed & occupied),
                          relaxed.any(), comfort if 0 < total <= 2 else 0.))
        if (step + 1) % 576 == 0:
            print(f"{type(p).__name__} · {step + 1}/{STEPS} bước", flush=True)


def run_arm(case, arm, output):
    require_kaggle()
    from research.energy import breakdown

    config = ROOT / "starter-kit/smart_buildings/training_scenarios" / case / "config.gin"
    recorder = Recorder()
    policy = {"A": Control, "B": Treatment}[arm]
    series, meta = breakdown.run(config, STEPS, SEED, policy, record=recorder)
    series.update(zip(DIAGNOSTICS, np.asarray(recorder.rows).T, strict=True))
    # Mỗi tiến trình chỉ ghi một biên nhận sau khi đã chấm đủ bước.
    with output.with_suffix(".tmp").open("wb") as stream:
        np.savez_compressed(stream, case=case, arm=arm, **series, **meta,
                            people_sha=recorder.people_sha.hexdigest(), commands=recorder.commands,
                            thermal_k=np.asarray(recorder.thermal))
    output.with_suffix(".tmp").replace(output)


def validate(a, case, arm):
    if (str(a["case"]) != case or str(a["arm"]) != arm or int(a["steps"]) != STEPS
            or int(a["seed"]) != SEED or a["commands"].shape != (STEPS,)):
        raise ValueError(f"Biên nhận sai ca, nhánh, seed hoặc số bước ở {case} {arm}.")
    for key in COMPONENTS + DIAGNOSTICS + POWER:
        if a[key].shape != (STEPS,) or not np.isfinite(a[key]).all():
            raise ValueError(f"Dữ liệu {key} không hợp lệ.")
    if not np.allclose(a["score"], a["comfort"] + a["energy"] + a["carbon"], atol=1e-8, rtol=1e-6):
        raise ValueError("Tổng ba thành phần không khớp điểm.")
    if arm == "A" and a["relaxed"].any():
        raise ValueError("Nhánh v6 đã nới thêm.")
    if (a["thermal_k"].ndim != 2 or a["thermal_k"].shape[0] != 2 or a["thermal_k"].shape[1] < 2
            or not np.isfinite(a["thermal_k"]).all()):
        raise ValueError("Thiếu số đo nhiệt sau hồi phục.")


def phases():
    idx = np.arange(STEPS)
    offset = (idx - FIRST) % 288
    active = (idx >= FIRST) & (idx < TAIL)
    return {"warmup": idx < FIRST, "afternoon": active & (offset < 72),
            "night": active & (offset >= 72) & (offset < 162),
            "morning": active & (offset >= 162), "tail": idx >= TAIL}


def compare(case, a, b):
    for arm, data in (("A", a), ("B", b)):
        validate(data, case, arm)
    for key in ("initial_sha", "occupancy_sha", "people_sha"):
        if str(a[key]) != str(b[key]):
            raise ValueError(f"{case} khác {key} giữa hai nhánh.")
    changed = a["commands"] != b["commands"]
    triggers = np.flatnonzero(b["relaxed_steps"])
    start = int(triggers[0]) if triggers.size else STEPS
    if changed[:start].any() or not np.array_equal(a["score"][:start], b["score"][:start]):
        raise ValueError(f"{case} lệch lệnh hoặc điểm trước lần nới đầu tiên.")
    def totals(mask):
        row = dict(case=case, steps=int(mask.sum()), changed_steps=int(changed[mask].sum()))
        for key in COMPONENTS + POWER:
            label = key.replace("_w", "_kwh")
            scale = 12000 if key in POWER else int(mask.sum())
            for arm, data in (("A", a), ("B", b)):
                row[arm + "_" + label] = float(data[key][mask].sum() / scale)
            row["delta_" + label] = row["B_" + label] - row["A_" + label]
        for arm, data in (("A", a), ("B", b)):
            for key in DIAGNOSTICS:
                row[arm + "_" + key] = float(data[key][mask].sum())
        row["delta_pct"] = 100 * row["delta_score"] / row["A_score"] if row["A_score"] else None
        row["delta_score_sum"] = row["delta_score"] * row["steps"]
        return row
    full = totals(np.ones(STEPS, dtype=bool))
    full["climate"] = case.split("/")[1].rsplit("_", 1)[0]
    full["first_relaxed_step"] = start if triggers.size else None
    full["initial_sha"] = str(a["initial_sha"])
    full["people_sha"] = str(a["people_sha"])
    thermal = np.abs(b["thermal_k"] - a["thermal_k"])
    for i, point in enumerate(("fri13", "sat06")):
        full[point + "_tank_gap_k"] = float(thermal[i, 0])
        full[point + "_max_room_gap_k"] = float(thermal[i, 1:].max())
    for arm, data in (("A", a), ("B", b)):
        full[arm + "_action_sha"] = str(data["action_sha"])
        full[arm + "_seconds"] = float(data["seconds"])
    parts = [dict(phase=name, **totals(mask)) for name, mask in phases().items()]
    return full, parts


def summary(rows, expected):
    if not rows:
        return {"complete": False, "pairs": 0}
    def pct(group):
        return 100 * sum(r["delta_score"] for r in group) / sum(r["A_score"] for r in group)
    by_climate = {c: pct([r for r in rows if r["climate"] == c])
                  for c in sorted({r["climate"] for r in rows})}
    means = {col: sum(r[col] for r in rows) / len(rows)
             for col in ("A_score", "B_score", "delta_comfort", "delta_energy", "delta_carbon")}
    savings = -means["delta_energy"] - means["delta_carbon"]
    complete = len(rows) == expected
    ok = (pct(rows) < 0 and savings > 0 and means["delta_comfort"] <= .25 * savings
          and max(by_climate.values()) <= .5 and any(r["changed_steps"] for r in rows))
    return dict(**means, pairs=len(rows), complete=complete, change_pct=pct(rows),
                climate_change_pct=by_climate, energy_carbon_saved=savings,
                comfort_share_pct=100 * means["delta_comfort"] / savings if savings > 0 else None,
                pass_screen=ok if complete else None,
                residual_cases=[r["case"] for r in rows if max(r["sat06_tank_gap_k"],
                                                               r["sat06_max_room_gap_k"]) > .1],
                changed_steps=sum(r["changed_steps"] for r in rows),
                relaxed_zone_steps=int(sum(r["B_relaxed"] for r in rows)),
                relaxed_errors=int(sum(r["B_relaxed_errors"] for r in rows)))


if __name__ == "__main__":
    run_arm(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
