"""Ghi nhiệt độ, nhãn tiện nghi và lệnh HBD cho ca Phoenix đã tái hiện lỗi."""

import argparse
from pathlib import Path

import numpy as np

from . import breakdown, study
from research.occupancy.benchmark_p0 import write_atomic, write_json


CASE = "building_0610/phoenix_7"
OUT = study.RUN.parent / "phoenix"
REPAIR = "hbd-hotguard"


def collect(config, steps, seed, policy_type):
    rows = []
    names = None

    class Instrumented(policy_type):
        def get_action(self, obs):
            flat = np.asarray(obs).reshape(-1)
            self.audit_outside = np.array([self._kelvin(flat[i], "outside_air_temperature_sensor", 290.)
                                           if i is not None else 290. for i in self.outside_col])[self.zone_ahu]
            return super().get_action(obs)

    def observe(env, policy, step):
        nonlocal names
        if names is None:
            hvac = env.building.simulator.hvac
            rooms = {vav: zone.zone_id for zone in env.building.zones for vav in hvac.get_vav_ids_for_zone(zone.zone_id)}
            names = [rooms[zone] for zone in policy.zones]
        # Chỉ thu thập sau quyết định. Simulator dùng cache cho cùng khoảng thời gian.
        reward, _ = env.get_reward_info_and_response()
        zone_info = [reward.zone_reward_infos[room] for room in names]
        estimate, target_low, target_high, reading = policy.debug
        conductance, supply, heating, now, mass = policy.applied[-1]
        action = policy.last_action
        rows.append((estimate, target_low, target_high, reading, conductance, supply, heating, mass,
                     policy.released.copy(), policy.load.copy(),
                     np.array([zone.zone_air_temperature for zone in zone_info]),
                     np.array([zone.cooling_setpoint_temperature for zone in zone_info]),
                     np.array([zone.heating_setpoint_temperature for zone in zone_info]),
                     np.array([zone.average_occupancy for zone in zone_info]),
                     action["continuous_action"][policy.damper_slot], action["continuous_action"][policy.valve_slot],
                     action["continuous_action"][policy.pressure_slot][policy.zone_ahu],
                     action["continuous_action"][policy.sat_slot][policy.zone_ahu],
                     action["discrete_action"][policy.zone_ahu], np.full(policy.nz, now), policy.audit_outside))

    trace, metadata = breakdown.run(config, steps, seed, Instrumented, observe)
    columns = ("estimate", "target_low", "target_high", "reading", "conductance", "supply", "heat_w", "mass",
               "released", "load_w", "actual", "cool_limit", "heat_limit", "occupants", "damper", "valve",
               "pressure", "setpoint", "ahu_on", "mode", "outside")
    archive = dict(zip(columns, np.moveaxis(np.array(rows), 1, 0), strict=True))
    return {**trace, **metadata, **archive, "rooms": np.array(names)}


def finalize():
    result = study.compare("dev", "hbd", REPAIR, 0.)
    _, before, after = next(pair for pair in result["pairs"] if pair[0] == CASE)
    tolerance = 1.e-8
    regressions = [(case, right["score"] - left["score"])
                   for case, left, right in result["pairs"] if case != CASE and right["score"] - left["score"] > tolerance]
    target_gain = after["score"] / before["score"] - 1.
    target_comfort = float(after["parts"][0] / before["parts"][0] - 1.)
    passed = target_gain < 0. and target_comfort < 0. and not regressions
    write_json(OUT / "decision.json", dict(passed=passed, pairs=len(result["pairs"]), arm=REPAIR,
                                           target_gain=target_gain, target_comfort=target_comfort,
                                           overall=result["total"], regressions=regressions,
                                           tolerance=tolerance))
    path = study.REPORTS / "phoenix_comfort.md"
    original = path.read_text(encoding="utf-8").split("\n## Kiểm tra 14 cặp phát triển\n", 1)[0].rstrip()
    notes = ["## Kiểm tra 14 cặp phát triển",
             f"Ca Phoenix đổi điểm {target_gain:+.3%}, phạt tiện nghi {target_comfort:+.3%}. "
             f"Mức đổi điểm trung bình trên 14 cặp là {result['total']:+.3%} so với HBD.",
             f"{len(regressions)}/13 cặp còn lại có điểm tăng quá sai số đo 0,00000001 điểm. "
             f"Bản sửa **{'đạt' if passed else 'không đạt'}** điều kiện hồi quy.",
             "[Điểm từng cặp](phoenix-guard-dev.md)"]
    if regressions:
        notes.append("Các cặp tăng điểm gồm " + ", ".join(f"`{case}` ({delta:+.8f})" for case, delta in regressions) + ".")
    write_atomic(path, "\n\n".join((original, *notes)) + "\n")
    print(f"Ca Phoenix {target_gain:+.3%}, hồi quy {len(regressions)}/13, {'đạt' if passed else 'không đạt'}.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=804)
    parser.add_argument("--arm", default="hbd")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--finalize", action="store_true")
    args = parser.parse_args()
    if args.finalize:
        finalize()
        return
    case, config, _, seed = next(job for job in study.jobs("dev") if job[0] == CASE)
    data = collect(config, args.steps, seed, study.policy_type(args.arm))
    if args.arm == "hbd":
        with np.load(study.out_path("dev", "hbd", case), allow_pickle=False) as original:
            for field in (*study.COMPONENTS, "people"):
                if not np.array_equal(data[field], original[field][:args.steps]):
                    raise ValueError(f"Không tái hiện đúng lịch sử trường {field}.")
    output = args.output or OUT / f"{args.arm}-{args.steps}.npz"
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez(output, **data)
    print(f"Đã ghi {args.steps} bước, {len(data['rooms'])} phòng. Tổng phạt tiện nghi {data['comfort'].sum():.6f}.",
          flush=True)


if __name__ == "__main__":
    main()
