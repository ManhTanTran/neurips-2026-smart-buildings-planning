"""P0 chỉ đọc chẩn đoán, không thay đổi lệnh hay gọi lại mô phỏng."""
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import project as p
from benchmark import OUT, SEEDS, VERSION, ROOT, factory, save_csv, train_config

CASE = "building_1015/minneapolis_2"
REF = json.loads((ROOT / "p0_ref.json").read_text("utf8"))


def window(t):
    return 180 <= t.hour * 60 + t.minute <= 600


def penalties(temp, lo, hi, people, count):
    cold, hot = max(lo-temp, 0.), max(temp-hi, 0.)
    d = cold + hot
    cost = d/5 if d <= 5 else 1 + ((d-5)/5)**2
    return cold, hot, .6*cost*people/count if count else 0.


def simulate(seed, gin):
    from smart_buildings.smart_control.simulator import vav, boiler
    c = vav.constants
    devices, tank, plan = {}, {}, {}
    rows = []
    zone_sha = hashlib.sha256()
    original = vav.Vav.compute_reheat_energy_rate
    advance = boiler.Boiler.apply_heat_draw

    def capture(v, supply_air_temp, input_water_temp):
        q = original(v, supply_air_temp, input_water_temp)
        h = v.hot_water_system
        g = v.flow_rate_demand * c.AIR_HEAT_CAPACITY * c.AIR_DENSITY
        water = v._reheat_flow_rate()
        devices[id(v)] = dict(valve=v.reheat_valve_setting, damper=v.damper_setting,
            flow=v.flow_rate_demand, max_flow=v.max_air_flow_rate, flow_ratio=v.supply_air_flow_ratio,
            static_pa=v.air_handler.supply_air_static_pressure_sensor,
            water_flow=water, pump_bar=h.differential_pressure_setpoint,
            water_k=input_water_temp, water_target_k=h._heat_source._supply_water_temperature_setpoint,
            supply_k=supply_air_temp, discharge_k=supply_air_temp+q/g if g else supply_air_temp,
            limit_k=v._max_discharge_air_temperature, coil_w=q,
            air_cap_w=g*max(0., v._max_discharge_air_temperature-supply_air_temp),
            water_cap_w=water*c.WATER_HEAT_CAPACITY*c.WATER_DENSITY*(input_water_temp-supply_air_temp),
            air_g=g, energy_balance=int(h.energy_balance))
        return q

    def capture_tank(b, coil_heat_w, outside_temp, duration_s):
        before = b._current_temperature
        ret = advance(b, coil_heat_w, outside_temp, duration_s)
        tank.update(tank_before_k=before, tank_after_k=b._current_temperature,
                    tank_max_rise_k=b._heating_rate*duration_s/60, draw_w=coil_heat_w,
                    burner_w=b._burner_heat_rate, outside_k=outside_temp)
        return ret

    vav.Vav.compute_reheat_energy_rate = capture
    boiler.Boiler.apply_heat_draw = capture_tank

    class Monitor:
        def __init__(self, meta, spec):
            self.policy = factory(meta, spec)

        def get_action(self, obs):
            plan.clear()
            devices.clear()
            tank.clear()
            policy = self.policy
            def inspect(frame, event, value):
                if event == "return" and frame.f_code is policy._decide.__func__.__code__:
                    data = frame.f_locals
                    for key in ("coil", "load", "water", "engaged", "outside"):
                        if key in data:
                            plan[key] = data[key]
            old = sys.getprofile()
            sys.setprofile(inspect)
            try:
                return policy.get_action(obs)
            finally:
                sys.setprofile(old)

    def record(env, monitor, stamp, action, info, resp):
        measured = env.building.current_timestamp
        counts = {k: float(v.average_occupancy) for k, v in info.zone_reward_infos.items()}
        zone_sha.update(json.dumps(counts, sort_keys=True, separators=(",", ":")).encode())
        if not window(measured):
            return
        policy = monitor.policy
        hvac = env.building.simulator._hvac
        estimate, low, high, reading = policy.debug
        rec = policy.applied[-1]
        predicted = policy._step_model(estimate, rec, plan["load"])
        need = (low-estimate)/policy.gain + policy.coupling*(low-rec[4]) - plan["load"]
        total = sum(counts.values())
        step = []
        for vid, v in hvac.vavs.items():
            for room in hvac.get_zones_for_vav(vid):
                if room not in counts:
                    continue
                i = policy.zones.index(v.device_id())
                z = info.zone_reward_infos[room]
                temp, lo, hi = z.zone_air_temperature, z.heating_setpoint_temperature, z.cooling_setpoint_temperature
                cold, hot, cost = penalties(temp, lo, hi, counts[room], total)
                dev = devices[id(v)]
                step.append(dict(seed=seed, time=str(stamp), measured=str(measured), room=room,
                    vav=v.device_id(), ahu=v.air_handler.device_id(), people=counts[room], total=total,
                    temp_k=temp, lo_k=lo, hi_k=hi, cold_k=cold, hot_k=hot, comfort=cost,
                    reading_k=reading[i], estimate_k=estimate[i], predicted_k=predicted[i],
                    low_k=low[i], high_k=high[i], mass_k=rec[4][i], gain=policy.gain[i],
                    lead_scale=policy.lead_scale, engaged=int(plan["engaged"]), now=int(rec[3]),
                    need_net_w=need[i], need_coil_w=max(0., need[i]+rec[0][i]*(low[i]-rec[1][i])),
                    plan_coil_w=plan["coil"][i], model_coil_w=rec[2][i], model_flow=rec[0][i]/policy.AIR_WK,
                    model_supply_k=rec[1][i], model_water_k=plan["water"],
                    pump_max_bar=policy.PUMP_MAX_BAR, design_pa=policy.DESIGN_PRESSURE,
                    **dev, **tank))
        assert len(step) == len(counts) == 43
        assert abs(sum(r["comfort"] for r in step)+.6*resp.normalized_productivity_regret)<1e-6
        rows.extend(step)

    trace, meta = p.run(gin, 2016, seed, Monitor, record=record)
    result = dict(seed=seed, version=VERSION, case=CASE, rows=len(rows),
                  score=abs(float(trace["score"].mean())), zone_sha=zone_sha.hexdigest(),
                  **{k:meta[k] for k in ("steps","action_sha","initial_sha","occupancy_sha","seconds")})
    ref = REF[str(seed)]
    assert len(rows)==7*85*43
    assert all(result[k]==ref[k] for k in ("steps","action_sha","initial_sha","occupancy_sha","zone_sha"))
    assert abs(result["score"]-ref["score"])<1e-12
    path = OUT / f"rooms_{seed}.csv.gz"
    save_csv(path, rows)
    result["log_sha"] = p.file_sha(path)
    p.write_json(OUT / f"{seed}.json", result)
    print("Đã đối chiếu khớp", seed, len(rows), "dòng", result["score"])


def main():
    OUT.mkdir(exist_ok=True)
    gin = train_config(CASE)

    def worker(seed):
        path = OUT / f"{seed}.json"
        if not path.exists():
            subprocess.run([sys.executable, __file__, str(seed), str(gin)], check=True)
        row = json.loads(path.read_text("utf8"))
        assert row["version"]==VERSION and row["log_sha"]==p.file_sha(OUT/f"rooms_{seed}.csv.gz")
        return row

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(worker, SEEDS))
    save_csv(OUT/"cases.csv", rows)
    p.write_json(OUT/"summary.json", dict(complete=True, runs=rows))


if __name__ == "__main__":
    if len(sys.argv)==3:
        simulate(int(sys.argv[1]), Path(sys.argv[2]))
    else:
        main()
