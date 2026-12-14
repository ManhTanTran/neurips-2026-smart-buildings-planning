"""P0 · Chỉ đọc các tín hiệu khi chạy lại hai policy trên Kaggle."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = Path("/kaggle/working")
JOBS = [(seed, arm) for seed in (73001, 73002) for arm in ("v23c", "a")]
PARTS = ["score", "comfort", "energy", "carbon"]


class Recorder:
    def __init__(self):
        self.rows = []
        self.coils = {}
        self.step = None
        self.people = sha256()
        self.commands = sha256()

    def attach(self, sim):
        # Quan sát giá trị trả về, không thay hàm của simulator hoặc controller.
        monitor = sys.monitoring
        tool = next(i for i in range(6) if monitor.get_tool(i) is None)
        monitor.use_tool_id(tool, "T12-P0")
        vav = next(iter(sim.hvac.vavs.values()))
        self.coil_code = vav.compute_reheat_energy_rate.__code__
        self.step_code = sim.execute_step_sim.__code__
        monitor.register_callback(tool, monitor.events.PY_RETURN, self.capture)
        for code in (self.coil_code, self.step_code):
            monitor.set_local_events(tool, code, monitor.events.PY_RETURN)

    def capture(self, code, offset, result):
        frame = sys._getframe(1)
        if code is self.coil_code:
            if frame.f_back.f_code is self.step_code:
                local = frame.f_locals
                self.coils[local["self"].device_id()] = (result, local["input_water_temp"])
        elif code is self.step_code:
            local = frame.f_locals
            ids = local["self"]._coupled_vavs
            self.step = (dict(local["avg_temps"]), dict(local["zone_q_aggregate"]),
                         dict(zip(ids, local["air_side_q"], strict=True)),
                         dict(zip(ids, local["air_side_supply_temp"], strict=True)))
            np.testing.assert_allclose(sum(v[0] for v in self.coils.values()), local["total_reheat_w"])

    def __call__(self, env, p, stamp, action, info, resp):
        sim = env.building.simulator
        if self.step is None or p.sense_dead or p.stats.get("guarded_steps") or p.k != len(self.rows)+1:
            raise ValueError(f"Thiếu dữ liệu hoặc policy gặp lỗi tại {stamp}")
        begin, total, air, supply = self.step
        rooms = [v.replace("VAV_", "room_") for v in p.zones]
        if len(set(rooms)) != 43 or set(rooms) != set(info.zone_reward_infos):
            raise ValueError("Sai danh sách 43 phòng.")
        if any(set(sim.hvac.get_zones_for_vav(v)) != {r} for v, r in zip(p.zones, rooms)):
            raise ValueError("Quan hệ VAV và phòng không còn 1–1.")
        devices = [sim.hvac.vavs[v] for v in p.zones]
        labels = [info.zone_reward_infos[r] for r in rooms]
        def field(key):
            return np.array([getattr(z, key) for z in labels], dtype="<f8")
        people = field("average_occupancy")
        self.people.update(people.tobytes())
        self.commands.update(sha256(action["continuous_action"].tobytes() +
                                    action["discrete_action"].tobytes()).hexdigest().encode("ascii"))
        np.testing.assert_allclose(sum(people), resp.total_occupancy)
        t = field("zone_air_temperature")
        lo, hi = field("heating_setpoint_temperature"), field("cooling_setpoint_temperature")
        estimate, target_lo, target_hi, reading = p.debug
        # Phát lại công thức thuần của mô hình với lệnh vừa chọn, không cập nhật policy.
        applied = p.applied[-1]
        forecast = p._step_model(estimate, applied, p._mode_load(applied[3]))
        before = np.asarray([begin[r] for r in rooms])
        cold, hot = np.maximum(lo-t, 0), np.maximum(t-hi, 0)
        contribution = 0.12 * people * (cold+hot) / max(people.sum(), 1.)
        np.testing.assert_allclose(contribution.sum(), -0.6*resp.normalized_productivity_regret,
                                   atol=1e-7, rtol=1e-5)
        valve = np.array([v.reheat_valve_setting for v in devices])
        damper = np.array([v.damper_setting for v in devices])
        coil = np.array([self.coils[v][0] for v in p.zones])
        air_w = np.array([air[v] for v in p.zones])
        active = (damper > 0) & np.array([v.max_air_flow_rate > 0 for v in devices])
        hvac = air_w + coil * active
        measured = pd.Timestamp(stamp) + pd.Timedelta(minutes=5)
        assert measured == sim.current_timestamp
        self.rows.append(dict(
            step=np.full(p.nz, p.k-1), time=[str(stamp)]*p.nz, measured=[str(measured)]*p.nz,
            room=rooms, vav=list(p.zones), ahu=[v.air_handler.device_id() for v in devices],
            people=people, sensor_k=reading, start_k=before, estimate_k=estimate,
            estimate_error_k=before-estimate, forecast_k=forecast, temp_k=t,
            forecast_error_k=t-forecast, target_low_k=target_lo, target_high_k=target_hi,
            heat_k=lo, cool_k=hi, cold_k=cold, hot_k=hot, comfort=contribution,
            valve_cmd=[v.reheat_valve_command for v in devices], valve=valve,
            valve_full=(valve >= 0.9999).astype(int), damper=damper, flow_m3_s=field("air_flow_rate"),
            flow_ratio=[v.supply_air_flow_ratio for v in devices],
            supply_k=[supply[v] for v in p.zones], water_k=[self.coils[v][1] for v in p.zones],
            coil_w=coil, air_w=air_w, hvac_w=hvac, zone_w=[total[r] for r in rooms],
            model_coil_w=applied[2].copy(), lead_scale=np.full(p.nz,p.lead_scale)))
        self.coils.clear()
        self.step = None

    def frame(self):
        return pd.DataFrame({k: np.concatenate([row[k] for row in self.rows]) for k in self.rows[0]})


def worker(seed, arm, n):
    from breakdown import run
    from diagnose import policies
    manifest = json.loads((ROOT / "manifest.json").read_bytes())
    ref = manifest["baseline"][f"{seed}_{arm}"]
    config = ROOT / f"starter-kit/smart_buildings/training_scenarios/building_1015/minneapolis_2_{seed}/config.gin"
    rec = Recorder()
    series, meta = run(config, n, seed, policies()[arm], record=rec)
    rows = rec.frame()
    assert len(rows) == n*43 and rows.room.nunique() == 43
    assert np.isfinite(rows.select_dtypes(include="number")).all().all()
    assert not rows.isna().any().any()
    assert meta["initial_sha"] == ref["initial_sha"]
    assert rec.commands.hexdigest() == ref[f"commands_{n}"]
    if n == 4:
        print(f"Đạt thử 4 bước · {seed} · {arm}", flush=True)
        return
    assert rec.people.hexdigest() == ref["people_sha"]
    for k in ("action_sha", "occupancy_sha"):
        assert meta[k] == ref[k]
    for k in PARTS:
        np.testing.assert_allclose(series[k].mean(), ref[k], rtol=1e-9, atol=1e-12)
    rows.insert(0, "arm", arm)
    rows.insert(0, "seed", seed)
    rows.to_csv(OUT / f"p0_{seed}_{arm}.csv.gz", index=False, compression={"method":"gzip","compresslevel":3})
    pd.DataFrame(series).assign(step=np.arange(n), seed=seed, arm=arm).to_csv(
        OUT / f"toa_{seed}_{arm}.csv.gz", index=False)
    print(f"Đã đối chiếu {n} lệnh và điểm từng thành phần · {seed} · {arm}", flush=True)


def summarize(folder):
    tables, details = [], []
    for seed, arm in JOBS:
        x = pd.read_csv(folder / f"p0_{seed}_{arm}.csv.gz")
        t = pd.to_datetime(x.measured)
        minute = t.dt.hour*60+t.dt.minute
        x["abs_error_k"] = x.forecast_error_k.abs()
        x["occupied_cold"] = ((x.people>0)&(x.cold_k>0)).astype(int)
        x["occupied_hot"] = ((x.people>0)&(x.hot_k>0)).astype(int)
        x["cold_full"] = ((x.cold_k>0)&(x.valve_full==1)).astype(int)
        x["comfort_micro"] = x.comfort*1e6/2016
        x["hvac_kwh"] = x.hvac_w/12000
        for a,b in [(0,1440),(240,360),(360,390),(360,480),(360,540),(360,600),(540,1140)]:
            sub = x[(minute>=a)&(minute<b)]
            table = sub.groupby(["seed","arm","room"],as_index=False).agg(
                comfort_micro=("comfort_micro","sum"), cold_max_k=("cold_k","max"),
                hot_max_k=("hot_k","max"), occupied_cold=("occupied_cold","sum"),
                occupied_hot=("occupied_hot","sum"), full_steps=("valve_full","sum"),
                cold_full=("cold_full","sum"), forecast_mae_k=("abs_error_k","mean"),
                bias_k=("forecast_error_k","mean"), hvac_kwh=("hvac_kwh","sum"))
            tables.append(table.assign(start_min=a,end_min=b))
        details.append(x[minute==360])
    detail = pd.concat(details)
    detail.to_csv(folder / "phong_0600.csv", index=False, encoding="utf-8-sig")
    table = pd.concat(tables)
    table.to_csv(folder / "tong_hop_phong.csv", index=False, encoding="utf-8-sig")
    keys = ["seed","room","start_min","end_min"]
    a = table[table.arm=="a"].drop(columns="arm").set_index(keys)
    v = table[table.arm=="v23c"].drop(columns="arm").set_index(keys)
    assert a.index.is_unique and a.index.equals(v.index)
    (v-a).reset_index().to_csv(folder / "v23c_tru_a.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    if sys.platform != "linux" or not OUT.is_dir() or not Path("/kaggle/input").is_dir():
        raise RuntimeError("Chỉ chạy mô phỏng trong Kaggle.")
    if len(sys.argv) > 1:
        worker(*JOBS[int(sys.argv[1])], int(sys.argv[2]))
    else:
        for n in (4,2016):
            print(f"Bắt đầu {n} bước mỗi nhánh", flush=True)
            def start(i):
                subprocess.run([sys.executable, "-B", "-u", __file__, str(i), str(n)], check=True)
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(start, range(len(JOBS))))
        summarize(OUT)
        print("Hoàn tất P0 · 346.752 dòng theo phòng.")
