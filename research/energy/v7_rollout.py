"""Chấm v6/v7 theo cặp và lưu trace nguyên tử sau mỗi ca hoàn chỉnh."""

from collections import defaultdict
import msvcrt
from datetime import timedelta
import os
import subprocess
import sys
import time

import numpy as np

from hvac.registry import ROOT, policy_type
from research.energy import breakdown, study
from research.occupancy.make_dataset import memory_available, MIB


class Recorder:
    def __init__(self, detailed, label):
        self.label = label
        self.detailed = detailed
        self.rows = defaultdict(list)
        self.meta = {}

    def __call__(self, env, policy, stamp, action, info, response):
        rows = self.rows
        if policy.stats.get("guarded_steps", 0):
            raise ValueError("Có lệnh dự phòng.")
        rows["flush"].append(bool(policy.flush_plans))
        rows["last"].append(bool(getattr(policy, "last_step_shutdown", False)))
        if len(rows["last"]) % 1440 == 0:
            print(f"{self.label}: {len(rows['last'])} bước.", flush=True)
        if not self.detailed:
            return
        if not self.meta:
            self.meta = dict(
                zone_names=policy.zones,
                zone_ahu=policy.zone_ahu,
                damper_slot=policy.damper_slot,
                valve_slot=policy.valve_slot,
                pressure_slot=policy.pressure_slot,
                sat_slot=policy.sat_slot,
                recirc_slot=policy.recirc_slot,
                day_start=policy.day_start,
                day_end=policy.day_end,
                knee=env.reward_function._productivity_deviation_ref,
            )
            self.room_keys = [z.replace("VAV_", "room_") for z in policy.zones]
            hvac = env.building.simulator.hvac
            self.fans = [hvac.vavs[policy.zones[g[0]]].air_handler for g in policy.members]
            self.meta["max_flow"] = [hvac.vavs[z].max_air_flow_rate for z in policy.zones]
        rows["fan_ahu_w"].append(
            [a.compute_intake_fan_energy_rate() + a.compute_exhaust_fan_energy_rate() for a in self.fans]
        )
        rows["pressure_pa"].append([a.supply_air_static_pressure_setpoint for a in self.fans])
        zones = [info.zone_reward_infos[k] for k in self.room_keys]
        rows["flow"].append([z.air_flow_rate for z in zones])
        rows["hot_k"].append([max(0.0, z.zone_air_temperature - z.cooling_setpoint_temperature) for z in zones])
        rows["cold_k"].append([max(0.0, z.heating_setpoint_temperature - z.zone_air_temperature) for z in zones])
        rows["room_people"].append([z.average_occupancy for z in zones])
        rows["continuous"].append(action["continuous_action"].copy())
        rows["discrete"].append(action["discrete_action"].copy())
        rows["startup"].append(not policy.morning_checked and stamp.hour < policy.day_start)
        rows["electric_cost"].append(response.electricity_energy_cost)
        rows["gas_cost"].append(response.natural_gas_energy_cost)
        end = env.building.current_timestamp
        watts = env.reward_function._sum_electricity_energy_rate(info)
        rows["electric_carbon"].append(
            env.reward_function._electricity_energy_cost.carbon(
                start_time=end - timedelta(seconds=300), end_time=end, energy_rate=watts
            )
        )
        rows["all_carbon"].append(response.carbon_emitted)

    def arrays(self):
        return dict(self.meta, **{k: np.asarray(v) for k, v in self.rows.items()})


def worker(suite, version, case):
    job = next(j for j in study.jobs(suite) if j[0] == case)
    path = study.out_path(suite, "hvac:" + version, case)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Windows tự nhả khóa khi tiến trình bị ngắt.
    with path.with_suffix(".lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            run_case(suite, version, case, job, path)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def run_case(suite, version, case, job, path):
    fingerprint = study.fingerprint(suite, "hvac:" + version, job)
    if path.exists():
        with np.load(path) as trace:
            if str(trace["fingerprint"]) != fingerprint or int(trace["steps"]) != job[2]:
                raise ValueError(f"Trace khác cấu hình: {path}")
        return
    rec = Recorder(version == "v7", f"{suite} {version} {case}")
    data, meta = breakdown.run(*job[1:], policy_type(version), record=rec)
    tmp = path.with_suffix(f".{os.getpid()}.npz")
    np.savez_compressed(tmp, **data, **meta, **rec.arrays(), fingerprint=fingerprint)
    tmp.replace(path)
    print(f"Đã lưu {suite} {version} {case}, điểm {data['score'].mean():.8f}.", flush=True)


def batch():
    tasks = [(s, v, j[0]) for s in ("screen", "dev") for j in study.jobs(s) for v in ("v7", "v6")]
    active = []
    failed = False
    while tasks or active:
        for process in active.copy():
            if process.poll() is not None:
                failed |= process.returncode != 0
                active.remove(process)
        if failed and not active:
            raise RuntimeError("Một ca lỗi. Các ca đã hoàn tất được giữ để tiếp tục.")
        free = memory_available() // MIB
        if tasks and not failed and len(active) < 3 and free >= (1800 if active else 900):
            task = tasks.pop(0)
            print(f"RAM trống {free} MiB, bắt đầu {' '.join(task)}.", flush=True)
            active.append(subprocess.Popen([sys.executable, "-X", "utf8", "-m", __spec__.name, *task], cwd=ROOT))
            time.sleep(8)
        else:
            time.sleep(3)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        batch()
    else:
        worker(*sys.argv[1:])
