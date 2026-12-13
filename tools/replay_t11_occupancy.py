"""Phát lại quan sát từ các log v6, không nạp simulator."""
import argparse
import ast
import json
from pathlib import Path
import re

import numpy as np

from hvac.policies.t11_occupancy.policy import T11OccupancyPolicy


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def policy_for(sidecar, starter):
    # Khôi phục metadata công khai từ cấu hình và thứ tự cột trong log.
    name = sidecar["identity"]["case"]["name"]
    folder = starter / "smart_buildings/training_scenarios" / name
    conf = (folder / "config.gin").read_text(encoding="utf-8")
    def field(key):
        return ast.literal_eval(re.search("^" + key + " = (.+)$", conf, re.M).group(1))
    fields = sidecar["action_fields"]
    cols = [s for s in fields if "run_command" not in s]
    def slots(text):
        return [i for i, s in enumerate(cols) if text in s]
    zones = {}
    for i in range(1, len(sidecar["zones"]) + 1):
        v = f"VAV_{i}"
        zones[v] = {k: cols.index(v + "_" + k) for k in
                    ("supply_air_damper_percentage_command", "reheat_valve_percentage_command")}
    norm = {}
    for key in ("zone_air_temperature_sensor", "outside_air_temperature_sensor"):
        prefix = key + r"_normalizer/set_observation_normalization_constants\."
        norm[key] = {k: field(prefix + k) for k in ("sample_mean", "sample_variance")}
    return T11OccupancyPolicy(dict(
        n_continuous_action=len(cols), n_discrete_action=len(fields) - len(cols),
        observation_field_names=sidecar["obs_fields"], observation_normalization_metadata=norm,
        zone_map=np.load(folder / "zone_map.npy"), zone_action_indices=zones,
        ahu_zone_assignments={k: field(k + "_rooms") for k in sidecar["ahus"]},
        temp_indices=slots("supply_air_temperature"), pressure_indices=slots("pressure"),
        water_indices=slots("supply_water_temperature"), recirculation_indices=slots("recirculation"),
        comfort_temp_window=(field("heating_setpoint_day"), field("cooling_setpoint_day"))))


def replay(folder, starter):
    info = read_json(folder / "pair.json")
    arm = info["v6_arm"]
    meta = read_json(folder / (arm + ".json"))
    p = policy_for(meta, starter)
    p.active = False
    idx = [meta["zones"].index(z.replace("VAV_", "room_")) for z in p.zones]
    with np.load(folder / (arm + ".npz")) as d:
        obs, ac, ad = d["observation"], d["continuous"], d["discrete"]
        truth = d["zone_occupancy"][:, idx]
    rows = []
    for i, o in enumerate(obs[:len(ac)]):
        a = p._decide(o)
        if (a["continuous_action"].tobytes() != ac[i].tobytes()
                or a["discrete_action"].tobytes() != ad[i].tobytes() or p.relaxed.any()):
            raise ValueError(f"Lệnh lệch ở {folder.name} bước {i}")
        hour = round(12 * p._clock(o)[0]) / 12 % 24
        vacant = (truth[i] == 0) & (13 <= hour < 19) & (truth[i].sum() > 0)
        rows.append([1, vacant.sum(), (p.released & vacant).sum(), (p.extra & vacant).sum(),
                     (p.extra & (truth[i] > 0)).sum()])

    # Bật T11 trên chuỗi quan sát cố định để kiểm đường đi của lệnh.
    # Không dùng nhãn của v6 để suy ra lợi ích hay độ chính xác sau đổi lệnh.
    p.reset()
    changed = relaxed = 0
    for i, o in enumerate(obs[:len(ac)]):
        a = p._decide(o)
        if p.sense_dead or np.any(p.released & p.relaxed):
            raise ValueError(f"Lỗi nhận diện tại {folder.name} bước {i}")
        if p.relaxed.any():
            assert p.count_1 >= 5 and np.all(p.extra[p.relaxed])
            assert 13 <= round(12 * p._clock(o)[0]) / 12 < 19
            relaxed += 1
        changed += (a["continuous_action"].tobytes() != ac[i].tobytes()
                    or a["discrete_action"].tobytes() != ad[i].tobytes())
        if changed and not relaxed:
            raise ValueError("Lệnh đổi trước lần nới đầu tiên.")
    return np.r_[np.sum(rows, axis=0), relaxed, changed]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--traces", type=Path, required=True)
    args = parser.parse_args()
    print("Ca, bước khớp, trống, v6 đúng, thêm đúng, thêm nhầm, bước nới, bước đổi lệnh")
    for split, count, expected in (("train", 8, [6240, 34492, 15976, 5220, 0]),
                                   ("validation", 4, [3120, 24990, 6569, 3831, 0])):
        samples = [f for f in sorted(args.traces.glob("p??"))
                   if read_json(f / "pair.json")["case"]["split"] == split]
        assert len(samples) == count
        records = []
        for folder in samples:
            row = replay(folder, args.starter)
            records.append(row)
            print(folder.name, row, flush=True)
        total = np.sum(records, axis=0)
        print(split, total, flush=True)
        assert np.array_equal(total[:5], expected) and total[5] and total[6]
