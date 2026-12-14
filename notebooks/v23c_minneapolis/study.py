"""Tìm nhóm tham số làm v23c mất tiện nghi ở building_1015/minneapolis_2.

Mỗi biến thể là v23c với đúng một nhóm tham số trả về giá trị v6.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import json
from pathlib import Path
import subprocess
import sys

CASE = "building_1015/minneapolis_2"
STEPS = 2016
SEEDS = (73001, 73002)
LIMIT = 0.25  # Ngưỡng tiện nghi của T6.
V23C = {
    "BASE_MARGIN": 0.020360496932592592,
    "COMFORT_W_PER_K": 35237.090026117505,
    "DISTURBANCE_RATE": 0.8259445016524578,
    "ELECTRIC_WEIGHT": 2.009121718601456,
    "GAIN_RATE": 0.006650783533799746,
    "LEAD_BASE_HOURS": 0.15637816981911082,
    "LEAD_HOURS_PER_K": 0.10568562980518825,
    "MARGIN_SIGMA": 2.3250934948652398,
}
GROUPS = {
    "khoi_dong": ("LEAD_BASE_HOURS", "LEAD_HOURS_PER_K"),
    "bien_an_toan": ("BASE_MARGIN", "MARGIN_SIGMA"),
    "toc_do_hoc": ("GAIN_RATE", "DISTURBANCE_RATE"),
    "trong_so": ("COMFORT_W_PER_K", "ELECTRIC_WEIGHT"),
}
CONFIGS = {"v6": {}, "v23c": V23C}
CONFIGS |= {name: {k: v for k, v in V23C.items() if k not in keys} for name, keys in GROUPS.items()}

# Biên nhận T6 đã chấm trên máy Windows, dùng để kiểm tra bộ chạy này.
T6 = {
    ("v6", 73001): (0.0368821488850663, "1510a2c434fe02368aceb22cdc290a19e25c831defae5a36f2f5c5817ec91a68"),
    ("v6", 73002): (0.03811960003382872, "bad302969a1f98bd8104402b72df4fd9b11745eda1cc3b2dadc79d7430ab37cf"),
    ("v23c", 73001): (0.036867811127014274, "a7c09f3dcf7c90afa193db6541204ef54b8286582bc9b28b9d1b287d5a7d04a4"),
    ("v23c", 73002): (0.038086230546728723, "75bd248c1be84ad742cbd5751be2a52d1fd08fb4dd094305f3699c2a504e95e4"),
}
OCCUPANCY = {
    73001: "e62da53ebc2ed8d98d190c808522bc73807182db5f3350172eadb80b0db2cf66",
    73002: "baaf22921f167ef110728a6daa1a72aa62ffba55724b0cee9d1f5edb7442ca36",
}


def worker(name, seed, steps, folder):
    import numpy as np
    from hvac.policies.v6_preflush.policy import V6Policy
    from research.energy import breakdown

    policy_type = type("Variant", (V6Policy,), dict(CONFIGS[name]))
    extra = []

    def record(env, policy, stamp, action, info, resp):
        zones = list(info.zone_reward_infos.values())
        cold = [max(0., z.heating_setpoint_temperature - z.zone_air_temperature) for z in zones]
        hot = [max(0., z.zone_air_temperature - z.cooling_setpoint_temperature) for z in zones]
        people = [z.average_occupancy for z in zones]
        extra.append((str(stamp), policy._flush_oat[-1] if policy._flush_oat else np.nan,
                      policy.stats["ahu_on_steps"], policy.lead_scale, max(cold), max(hot),
                      float(np.dot(cold, people)), float(np.dot(hot, people))))

    series, meta = breakdown.run(Path("scenarios") / CASE / "config.gin", steps, seed, policy_type, record=record)
    guarded = extra and "guarded_steps" in meta["policy_diagnostics"]
    folder = Path(folder)
    keys = ("hour", "weekday", "score", "comfort", "energy", "carbon", "people", "mean_zone_k", "gas_w", "fan_w")
    more = ("time", "outside_k", "ahu_on_total", "lead_scale", "max_cold_k", "max_hot_k", "cold_people_k", "hot_people_k")
    with open(folder / f"{name}-{seed}.csv", "w", newline="", encoding="utf-8") as stream:
        out = csv.writer(stream)
        out.writerow(more + keys)
        for i, row in enumerate(extra):
            out.writerow(row + tuple(float(series[k][i]) for k in keys))
    total = np.diff([0] + [r[2] for r in extra])
    hour, day, comfort = series["hour"], series["weekday"], series["comfort"]
    receipt = dict(
        config=name, seed=seed, steps=steps, params=CONFIGS[name],
        **{k: float(series[k].mean()) for k in ("score", "comfort", "energy", "carbon")},
        comfort_first_2h=float(comfort[(hour >= 6) & (hour < 8)].sum() / steps),
        comfort_rest=float(comfort[~((hour >= 6) & (hour < 8))].sum() / steps),
        cold_people_k=float(sum(r[6] for r in extra)), hot_people_k=float(sum(r[7] for r in extra)),
        prestart_hours=float(((total > 0) & (hour < 6) & (day < 5)).sum() / 12),
        guarded=bool(guarded),
        **{k: meta[k] for k in ("initial_sha", "action_sha", "occupancy_sha", "seconds")})
    (folder / f"{name}-{seed}.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")


def launch(name, seed, steps, folder):
    done = subprocess.run([sys.executable, "-X", "utf8", "-u", "study.py", name, str(seed), str(steps), str(folder)],
                          capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise RuntimeError(f"Lỗi ở {name}, seed {seed}:\n{done.stderr[-3000:]}")
    return json.loads((Path(folder) / f"{name}-{seed}.json").read_text(encoding="utf-8"))


def ratio(row, base):
    """Phần tiết kiệm bị tiện nghi ăn mất. None nghĩa là không tiết kiệm được gì."""
    saved = base["energy"] + base["carbon"] - row["energy"] - row["carbon"]
    return (row["comfort"] - base["comfort"]) / saved if saved > 0 else None


def analyse(rows):
    table = {(r["config"], r["seed"]): r for r in rows}
    for seed in SEEDS:
        for field in ("initial_sha", "occupancy_sha"):
            if len({table[c, seed][field] for c in CONFIGS}) != 1:
                raise ValueError(f"Các cấu hình không cùng {field} ở seed {seed}.")
    lines, verdicts = [], {}
    for name in CONFIGS:
        ok = []
        for seed in SEEDS:
            row, base, ref = table[name, seed], table["v6", seed], table["v23c", seed]
            share = ratio(row, base)
            lost = ref["comfort"] - base["comfort"]
            lines.append(dict(
                config=name, seed=seed, score=row["score"],
                vs_v6_pct=100 * (row["score"] / base["score"] - 1),
                vs_v23c_pct=100 * (row["score"] / ref["score"] - 1),
                comfort=row["comfort"], energy=row["energy"], carbon=row["carbon"],
                comfort_share_pct=None if share is None else 100 * share,
                comfort_recovered_pct=100 * (ref["comfort"] - row["comfort"]) / lost if lost > 0 else None,
                comfort_first_2h=row["comfort_first_2h"], comfort_rest=row["comfort_rest"],
                cold_people_k=row["cold_people_k"], hot_people_k=row["hot_people_k"],
                prestart_hours=row["prestart_hours"]))
            ok.append(share is not None and share <= LIMIT and row["score"] < ref["score"])
        if name in GROUPS:
            verdicts[name] = "đạt" if all(ok) else "chưa rõ" if any(ok) else "không đạt"
    checks = []
    for (name, seed), (score, action) in T6.items():
        row = table[name, seed]
        checks.append(dict(config=name, seed=seed, score_diff_pct=100 * (row["score"] / score - 1),
                           same_actions=row["action_sha"] == action,
                           same_occupancy=row["occupancy_sha"] == OCCUPANCY[seed]))
    return dict(rows=lines, verdicts=verdicts, t6_checks=checks, guarded=[f"{r['config']}-{r['seed']}" for r in rows if r["guarded"]])


def main(output, slots):
    output = Path(output)
    runs = output / "v23c_minneapolis_runs"
    runs.mkdir(parents=True, exist_ok=True)
    probe = Path("probe")
    probe.mkdir(exist_ok=True)
    launch("v23c", SEEDS[0], 4, probe)
    print("Đạt lượt thử 4 bước.", flush=True)
    rows = []
    with ThreadPoolExecutor(slots) as pool:
        # v6 và v23c chạy trước để phát hiện sớm nếu lệch biên nhận T6.
        jobs = [pool.submit(launch, name, seed, STEPS, runs) for name in CONFIGS for seed in SEEDS]
        try:
            for job in as_completed(jobs):
                row = job.result()
                rows.append(row)
                print(f"[{len(rows)}/{len(jobs)}] {row['config']} · seed {row['seed']} · điểm {row['score']:.8f} "
                      f"· tiện nghi {row['comfort']:.8f} · {row['seconds']:.0f} giây", flush=True)
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    result = analyse(rows)
    (output / "v23c_minneapolis_result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(output / "v23c_minneapolis_table.csv", "w", newline="", encoding="utf-8-sig") as stream:
        out = csv.DictWriter(stream, result["rows"][0])
        out.writeheader()
        out.writerows(result["rows"])


if __name__ == "__main__":
    if sys.argv[1] == "main":
        main(sys.argv[2], int(sys.argv[3]))
    else:
        worker(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
