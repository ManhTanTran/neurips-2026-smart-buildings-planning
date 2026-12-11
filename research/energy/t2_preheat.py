"""Thu và phân tích trace fast_6 cho pha khởi động theo từng AHU."""

import argparse
from contextlib import chdir
from datetime import date, timedelta
from hashlib import file_digest, sha256
import json
import msvcrt
from pathlib import Path
import random
import re
import subprocess
from time import perf_counter_ns

import numpy as np

from hvac.policies.v6_preflush.policy import V6Policy
from hvac.policies.v12_per_ahu_preheat.policy import V12Policy, ahu_leads


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "experiments/tracks/t2"
STEPS = 1440
SEED = 72001
TRAIN = tuple(f"building_train_8/{weather}" for weather in
              ("fairbanks_8", "atlanta_1", "denver_6", "phoenix_4", "singapore_7"))
MINNEAPOLIS = "building_0803/minneapolis_1"
CASES = (*TRAIN, MINNEAPOLIS)
PARTS = ("comfort", "energy", "carbon", "score")
W_TO_KWH = 300 / 3_600_000


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def provenance(starter, config, arm):
    weather = re.search(r"^weather_csv_path = ['\"]([^'\"]+)", config.read_text(encoding="utf-8"), re.M)
    paths = [config, config.with_name("floor_plan.npy"), config.with_name("zone_map.npy"),
             starter / weather[1], Path(__file__)]
    for folder in ("common", "policies/v1_modular", "policies/v2_hot_guard",
                   "policies/v3_cma", "policies/v6_preflush", "policies/v12_per_ahu_preheat"):
        paths.extend(sorted((ROOT / "hvac" / folder).glob("*.py")))
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=starter, text=True).strip()
    return json.dumps(dict(arm=arm, seed=SEED, steps=STEPS, starter=revision,
                           sources={p.as_posix(): digest(p) for p in paths}), sort_keys=True)


def ratio(num, denom):
    return num / denom if denom > 0 else 0.0


def record_morning(stamp, env, policy, action, info, response, score, now, engaged, lead, wait):
    sim = env.building.simulator
    system = sim.hvac.air_handler
    recirc = sim._recirculation_temps(sim.building.get_zone_average_temps())
    oat = sim._weather_controller.get_current_temp(env.building.current_timestamp)
    units = system.ahus if hasattr(system, "ahus") else (system,)
    units = [units[int(name.rsplit("_", 1)[1]) - 1] for name in policy.ahus]
    run = np.array([unit.run_command for unit in units], dtype=bool)
    if not np.array_equal(run, action["discrete_action"][:policy.na]):
        raise ValueError("Lệnh RUN gửi khác lệnh simulator áp dụng.")
    fan = np.array([unit.compute_intake_fan_energy_rate() + unit.compute_exhaust_fan_energy_rate()
                    for unit in units])
    cooling = np.array([
        unit.compute_cooling_electrical_energy_rate(recirc[unit.device_id()], oat)
        if unit.device_id() in recirc else 0.0 for unit in units
    ])
    ahus = info.air_handler_reward_infos.values()
    if not np.allclose((fan.sum(), cooling.sum()),
                       (sum(a.blower_electrical_energy_rate for a in ahus),
                        sum(a.air_conditioning_electrical_energy_rate for a in ahus)), rtol=1e-6, atol=0.01):
        raise ValueError("Công suất AHU không cộng về công tơ chung.")
    boilers = info.boiler_reward_infos.values()
    gas = sum(b.natural_gas_heating_energy_rate for b in boilers)
    pump = sum(b.pump_electrical_energy_rate for b in boilers)
    elec = fan.sum() + cooling.sum() + pump
    flush = np.isin(np.arange(policy.na), [p["ahu"] for p in policy.flush_plans])
    due = np.isfinite(lead) & (wait <= lead) & (not now)
    early = run & ~due & ~flush & engaged & (not now)
    early_elec = (fan[early] + cooling[early]).sum()
    end = env.building.current_timestamp
    elec_carbon = env.reward_function._electricity_energy_cost.carbon(
        start_time=end - timedelta(seconds=300), end_time=end, energy_rate=elec
    )
    # Toàn bộ gas và điện bơm dùng chung trong bước có RUN sớm là phần cộng bảo thủ.
    e_share = ratio(response.electricity_energy_cost,
                    response.electricity_energy_cost + response.natural_gas_energy_cost)
    c_share = ratio(elec_carbon, response.carbon_emitted)
    shared = bool(early.any())
    elec_share = ratio(early_elec + pump * shared, elec)
    ceiling = (score[1] * (e_share * elec_share + (1 - e_share) * shared)
               + score[2] * (c_share * elec_share + (1 - c_share) * shared))
    return (stamp.isoformat(), run, due, early, lead, fan, cooling, gas, pump,
            gas * shared, ceiling)


def simulate(starter, config, arm):
    from smart_buildings import evaluate

    policy_type = {"v6": V6Policy, "v12": V12Policy}[arm]

    class TracedPolicy(policy_type):
        def _targets(self, obs, estimate, hour, day):
            targets = super()._targets(obs, estimate, hour, day)
            self.t2_inputs = (targets[2], targets[3], estimate, self._hours_to_start(hour, day))
            return targets

    random.seed(1701)
    np.random.seed(1701)
    actions, occupancy = sha256(), sha256()
    metrics, ms, mornings, deferred = [], [], [], []
    with chdir(starter):
        env = evaluate.load_hybrid_environment(config)
        env.metrics_path = None
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, config.parent)
        policy = TracedPolicy(meta, spec)
        env.building._occupancy._random_state.seed(SEED)
        obs, _ = env.reset()
        initial_sha = sha256(obs.tobytes()).hexdigest()
        original_reward = env.get_reward_info_and_response
        measured = None

        def capture_reward():
            nonlocal measured
            measured = original_reward()
            return measured

        env.get_reward_info_and_response = capture_reward
        for step in range(STEPS):
            stamp = env.building.current_timestamp
            started = perf_counter_ns()
            action = policy.get_action(obs)
            ms.append((perf_counter_ns() - started) / 1e6)
            action = evaluate.validate_action(action, spec)
            for values in action.values():
                actions.update(values.tobytes())
            if policy.stats.get("guarded_steps", 0):
                raise ValueError(f"Có lệnh dự phòng ở bước {step + 1}.")
            now, engaged, estimate, wait = policy.t2_inputs
            deferred.append(np.count_nonzero(getattr(policy, "deferred_ahus", None)))
            measured = None
            obs, reward, terminal, truncated, _ = env.step(action)
            if (measured is None or not np.isfinite(reward)
                    or ((terminal or truncated) and step + 1 < STEPS)):
                raise ValueError(f"Simulator thiếu phản hồi hoặc kết thúc ở bước {step + 1}.")
            info, response = measured
            occupancy.update(np.float64(response.total_occupancy).tobytes())
            score = (-0.6 * response.normalized_productivity_regret,
                     0.2 * response.normalized_energy_cost, 0.2 * response.normalized_carbon_emission,
                     -reward)
            if not np.isclose(sum(score[:3]), score[3], atol=1e-8, rtol=1e-6):
                raise ValueError(f"Điểm thành phần lệch ở bước {step + 1}.")
            metrics.append(score)
            if stamp.hour + stamp.minute / 60 < policy.day_start:
                lead = ahu_leads(policy, estimate)
                mornings.append(record_morning(stamp, env, policy, action, info, response,
                                               score, now, engaged, lead, wait))
            if (step + 1) % 288 == 0:
                print(f"{config.parent.name} · {arm} · {step + 1}/{STEPS} bước", flush=True)
    names = ("stamp", "run", "due", "early", "lead", "fan", "cooling", "gas", "pump", "early_gas", "ceiling")
    return dict(**dict(zip(names, map(np.asarray, zip(*mornings, strict=True)), strict=True)),
                metrics=metrics, ms=ms, deferred=deferred, ahus=policy.ahus,
                initial_sha=initial_sha, actions_sha=actions.hexdigest(), occupancy_sha=occupancy.hexdigest())


def case_files(starter, case, arm):
    directory = starter / "smart_buildings/training_scenarios" if case in TRAIN else (
        ROOT / "experiments/occupancy/p2/scenarios"
    )
    config = directory / case / "config.gin"
    path = OUTPUT / f"{arm}-{case.replace('/', '__')}.npz"
    return config, path


def check_trace(trace, key, path):
    if str(trace["provenance"]) != key or trace["metrics"].shape != (STEPS, len(PARTS)):
        raise ValueError(f"Trace khác cấu hình, mã nguồn hoặc số bước · {path}.")


def run_case(starter, case, arm):
    config, path = case_files(starter, case, arm)
    key = provenance(starter, config, arm)
    if path.exists():
        with np.load(path) as data:
            check_trace(data, key, path)
        print(f"Dùng lại trace đã kiểm nguồn · {case} · {arm}.", flush=True)
        return
    with (OUTPUT / "simulation.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        free_kib = int(subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"],
            text=True,
        ).strip())
        if free_kib < 4 * 1024**2:
            raise RuntimeError(f"RAM trống {free_kib / 1024**2:.2f} GiB. Cần 4 GiB để bắt đầu.")
        data = simulate(starter, config, arm)
        temporary = path.with_suffix(".tmp.npz")
        np.savez_compressed(temporary, **data, provenance=key)
        temporary.replace(path)


def summarize_case(path, key, include_monday):
    with np.load(path) as t:
        check_trace(t, key, path)
        stamp = t["stamp"]
        run, due, early = (t[name] for name in ("run", "due", "early"))
        by_morning = []
        for morning in sorted({s[:10] for s in stamp}):
            idx = np.flatnonzero(np.char.startswith(stamp, morning))
            by_ahu = []
            for a, name in enumerate(t["ahus"]):
                on, needed = idx[run[idx, a]], idx[due[idx, a]]
                by_ahu.append(dict(ahu=str(name), first_on=stamp[on[0]].item() if on.size else None,
                                   first_due=stamp[needed[0]].item() if needed.size else None,
                                   early_steps=int(early[idx, a].sum()),
                                   fan_kwh=float(t["fan"][idx, a].sum() * W_TO_KWH),
                                   cooling_kwh=float(t["cooling"][idx, a].sum() * W_TO_KWH)))
            monday = date.fromisoformat(morning).weekday() == 0
            if include_monday or not monday:
                by_morning.append(dict(date=morning, monday=monday,
                                       gas_kwh=float(t["gas"][idx].sum() * W_TO_KWH), ahus=by_ahu))
        return dict(score=dict(zip(PARTS, map(float, t["metrics"].mean(axis=0)), strict=True)),
                    ceiling_score=float(t["ceiling"].sum() / STEPS),
                    early_ahu_steps=int(early.sum()),
                    early_fan_kwh=float(t["fan"][early].sum() * W_TO_KWH),
                    early_cooling_kwh=float(t["cooling"][early].sum() * W_TO_KWH),
                    early_window_gas_kwh=float(t["early_gas"].sum() * W_TO_KWH),
                    deferred_steps=int(np.count_nonzero(t["deferred"])),
                    deferred_ahu_steps=int(t["deferred"].sum()),
                    ms_mean=float(t["ms"].mean()), ms_max=float(t["ms"].max()),
                    initial_sha=str(t["initial_sha"]), actions_sha=str(t["actions_sha"]),
                    occupancy_sha=str(t["occupancy_sha"]),
                    mornings=by_morning)


def summary(starter, arm):
    results = {}
    for case in CASES:
        config, path = case_files(starter, case, arm)
        monday = case.split("/")[1].startswith(("fairbanks", "minneapolis", "atlanta"))
        results[case] = summarize_case(path, provenance(starter, config, arm), monday)
    scores = np.array([row["score"]["score"] for row in results.values()])
    ceilings = np.array([row["ceiling_score"] for row in results.values()])
    # Bootstrap chính xác hai cụm; năm ca của tòa train đi cùng nhau.
    group_scores = np.array([scores[:-1].sum(), scores[-1]])
    group_ceilings = np.array([ceilings[:-1].sum(), ceilings[-1]])
    draws = np.array([[0, 0], [0, 1], [1, 0], [1, 1]])
    boot = 100 * group_ceilings[draws].sum(axis=1) / group_scores[draws].sum(axis=1)
    return dict(cases=results, buildings=2, steps_per_case=STEPS, seed=SEED,
                ceiling_pct=float(100 * ceilings.sum() / scores.sum()),
                ceiling_bootstrap_95_pct=np.quantile(boot, [0.025, 0.975], method="inverted_cdf").tolist())


def compare_fast(candidate, baseline):
    deltas = []
    base_scores = []
    for case in CASES:
        left = baseline["cases"][case]
        right = candidate["cases"][case]
        if any(left[key] != right[key] for key in ("initial_sha", "occupancy_sha")):
            raise ValueError(f"Quan sát ban đầu hoặc chuỗi người không khớp · {case}.")
        right["delta"] = {key: right["score"][key] - left["score"][key] for key in PARTS}
        right["delta_pct"] = 100 * right["delta"]["score"] / left["score"]["score"]
        deltas.append(right["delta"]["score"])
        base_scores.append(left["score"]["score"])
    group_deltas = np.array([sum(deltas[:-1]), deltas[-1]])
    group_scores = np.array([sum(base_scores[:-1]), base_scores[-1]])
    draws = np.array([[0, 0], [0, 1], [1, 0], [1, 1]])
    boot = 100 * group_deltas[draws].sum(axis=1) / group_scores[draws].sum(axis=1)
    candidate["delta_vs_parent_pct"] = 100 * sum(deltas) / sum(base_scores)
    candidate["bootstrap_pct"] = np.quantile(boot, [0.025, 0.975], method="inverted_cdf").tolist()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("v6", "v12"))
    parser.add_argument("starter", type=Path, help="Đường dẫn starter-kit đã khóa.")
    parser.add_argument("--case", choices=CASES, help="Chạy lại từ ca cụ thể.")
    parser.add_argument("--summary", action="store_true", help="Chỉ tổng hợp trace đã có.")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    config = args.starter.resolve()
    if args.arm == "v12":
        baseline = summary(config, "v6")
        if baseline["ceiling_pct"] < 0.5:
            raise ValueError("Trần đo được dưới 0,5%. Dừng trước khi chấm v12.")
    if not args.summary:
        for case in (args.case,) if args.case else CASES:
            run_case(config, case, args.arm)
    if args.summary or args.case is None:
        data = summary(config, args.arm)
        if args.arm == "v12":
            compare_fast(data, baseline)
        result = OUTPUT / f"{args.arm}-fast_6.json"
        result.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                          encoding="utf-8")
        print(f"Đã tổng hợp {args.arm} · {result}.", flush=True)


if __name__ == "__main__":
    main()
