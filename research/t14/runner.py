"""Chạy mỗi rollout trong tiến trình Python riêng, chỉ trên Kaggle."""
import json

import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import numpy as np
from adapter import make_policy
from metrics import jobs, name, compare, validate

ROOT = Path(__file__).resolve().parent
OUT = Path("/kaggle/working/t14")
MANIFEST = ROOT / "manifest.json"
RUN = sha256(MANIFEST.read_bytes()).hexdigest()


def worker(job):
    import resource
    from breakdown import run
    from controller import SubmissionPolicy
    from modified import SubmissionPolicy as Modified

    phase, case, seed, arm, steps = job
    cls = SubmissionPolicy if arm == "base" else make_policy(Modified, arm)
    config = ROOT / "starter-kit/smart_buildings/training_scenarios" / f"{case}_{seed}/config.gin"
    rows, hot, cold, commands, states = [], [], [], [], []
    people = sha256()
    zone_names = []
    start = time.perf_counter()

    def record(env, p, stamp, action, info, resp):
        nonlocal first
        if not rows:
            first = time.perf_counter()
            zone_names.extend(p.zones)
        if p.sense_dead or p.stats.get("guarded_steps") or p.k != len(rows) + 1 or getattr(p, "t14_fallback", False):
            raise ValueError(f"Lỗi controller tại {stamp}")
        zones = [info.zone_reward_infos[z.replace("VAV_", "room_")] for z in p.zones]
        cnt = np.array([z.average_occupancy for z in zones], dtype="<f8")
        if not np.isclose(cnt.sum(), resp.total_occupancy):
            raise ValueError(f"Sai số người tại {stamp}")
        people.update(cnt.tobytes())
        hot.append([max(0., z.zone_air_temperature - z.cooling_setpoint_temperature) for z in zones] * cnt)
        cold.append([max(0., z.heating_setpoint_temperature - z.zone_air_temperature) for z in zones] * cnt)
        commands.append(sha256(action["continuous_action"].tobytes() +
                               action["discrete_action"].tobytes()).hexdigest())
        if phase == "K0":
            digest = sha256()
            for x in (p.gain, p.load, p.mass, p.noise, p.seen, p.released, p.last_flow,
                      p.morning_checked, p.heat_clock, p.boost_until, p.lead_scale, list(p._flush_oat)):
                digest.update(np.asarray(x).tobytes())
            for entry in p.applied:
                for x in entry:
                    digest.update(np.asarray(x).tobytes())
            states.append(digest.hexdigest())
        rows.append((*getattr(p, "t14", (0, 0, 0., 0., 0.)), p.lead_scale,
                     bool(p.flush_diagnostic.get("quyết_định")), p.day_start))

    first = start
    data, meta = run(config, steps, seed, cls, record=record)
    finish = time.perf_counter()
    cols = ("eligible", "zones_active", "dh", "dc", "clip", "lead", "flush", "day_start")
    data.update(zip(cols, np.asarray(rows).T, strict=True))
    data.update(meta, run_id=RUN, job=json.dumps(job), people_sha=people.hexdigest(),
                zone_names=zone_names, hot=hot, cold=cold, commands=commands, states=states,
                init_s=first-start, rate=(steps-1)/(finish-first),
                rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
    tmp = OUT / (name(job) + ".tmp.npz")
    np.savez_compressed(tmp, **data)
    tmp.replace(OUT / (name(job) + ".npz"))
    print(f"Đã lưu {name(job)} trong {time.perf_counter()-finish:.2f} giây", flush=True)


def execute(job):
    path = OUT / (name(job) + ".npz")
    signature = path.with_suffix(".sha256")
    if not (path.exists() and signature.exists() and
            sha256(path.read_bytes()).hexdigest() == signature.read_text()):
        subprocess.run([sys.executable, "-B", "-u", __file__, "worker", json.dumps(job)],
                       cwd=ROOT, check=True)
        with np.load(path) as f:
            validate(f, job, RUN)
        signature.write_text(sha256(path.read_bytes()).hexdigest())
    else:
        with np.load(path) as f:
            validate(f, job, RUN)
        print("Dùng lại kết quả đã kiểm tra", name(job), flush=True)


def main(phase, workers):
    OUT.mkdir(exist_ok=True)
    plan = jobs(phase)
    if phase == "K1":
        compare(OUT, jobs("K0"), RUN)
    batches = [(workers, plan)] if phase == "K1" else [(1, plan[:2]), (workers, plan[2:])]
    for count, batch in batches:
        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=count) as pool:
            list(pool.map(execute, batch))
        elapsed = time.perf_counter()-start
        print(f"{phase} · {count} tiến trình · {elapsed:.1f} giây gồm cả đọc cache", flush=True)
    compare(OUT, plan, RUN)


if __name__ == "__main__":
    if sys.platform != "linux" or not Path("/kaggle/input").is_dir():
        raise RuntimeError("Chỉ chạy mô phỏng trên Kaggle.")
    if sys.argv[1] == "worker":
        worker(json.loads(sys.argv[2]))
    else:
        main(sys.argv[1], int(sys.argv[2]))

