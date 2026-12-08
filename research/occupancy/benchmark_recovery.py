"""So theo cặp các giờ dừng nới và chi phí hồi nhiệt."""

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import time

import numpy as np
import yaml

from .base_policy import ColdTankPolicy, ROOT, STARTER
from .benchmark_p0 import SCENARIOS, write_json
from .benchmark_p4 import MODEL, SEEDS, STEPS, result_path as p45_path
from .compare_online import CASES, SEED, result_path as p40_path
from .expand_p3 import sha256
from .make_dataset import GENERATED_SCENARIOS, MIB, memory_available, room_count, wait_for_memory
from .recovery_policy import GuardedRecoveryPolicy, LegacyRecoveryPolicy
from .rollout import OUTPUT, chdir


RUN = OUTPUT / "p4-recovery"
ARMS = {"19": (1140, 0), "17": (1020, 0), "18": (1080, 0), "17-am": (1020, 30), "18-am": (1080, 30)}
PHASES = ("afternoon", "night", "morning_occupied", "morning_empty")
MIN_EXTRA_GAIN = .001


@dataclass(frozen=True)
class Episode:
    suite: str
    case: str
    seed: int
    steps: int
    config: str

    @property
    def climate(self):
        return self.case.split("/")[1].rsplit("_", 1)[0]

    def path(self, arm):
        return RUN / self.suite / f"{self.case.replace('/', '__')}-{self.seed}-{self.steps}-{arm}.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def recovery_episodes():
    legacy = [case for climate in ("singapore", "atlanta") for case in CASES[climate]]
    modern = [cases[0] for cases in CASES.values()]
    for suite, cases, seeds in (("p40", legacy, (SEED,)), ("p45", modern, SEEDS)):
        for case in cases:
            root = SCENARIOS if case.startswith("building_train_") else GENERATED_SCENARIOS
            for seed in seeds:
                yield Episode(suite, case, seed, STEPS, str(root / case / "config.gin"))


def identity(episode, arm, hashes):
    folder = Path(episode.config).parent
    weather_config = STARTER / "smart_buildings/weather" / (episode.case.split("/")[1] + ".yaml")
    weather = weather_config.parent / yaml.safe_load(weather_config.read_text(encoding="utf-8"))["weather_csv"]
    artifacts = [folder / name for name in ("config.gin", "floor_plan.npy", "zone_map.npy")]
    sources = (list(hashes.values()), [sha256(path) for path in (*artifacts, weather_config, weather)])
    payload = (asdict(episode), arm, ARMS.get(arm), sources)
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def source_hashes():
    names = ("base_policy.py", "online.py", "features.py", "occupancy_policy.py",
             "recovery_policy.py", "benchmark_recovery.py")
    return {**{name: sha256(Path(__file__).with_name(name)) for name in names}, "model": sha256(MODEL)}


def phase_index(minute, occupied):
    if 780 <= minute < 1140:
        return 0
    if minute >= 1140 or minute < 360:
        return 1
    return 2 if occupied else 3


def simulations_policy(episode, arm):
    from joblib import load

    if arm == "base":
        return ColdTankPolicy
    parent = LegacyRecoveryPolicy if episode.suite == "p40" else GuardedRecoveryPolicy
    cutoff, early = ARMS[arm]

    class Candidate(parent):
        MODELS = load(MODEL)
        SETBACK_K = 1.5
        CUTOFF_MINUTE = cutoff
        EARLY_MINUTES = early

    return Candidate


def simulate(episode, arm, key):
    from smart_buildings import evaluate
    from smart_buildings.smart_control.simulator.randomized_arrival_departure_occupancy import OccupancyStateEnum

    if episode.seed == 17321:
        raise ValueError("Seed công khai không được dùng để chấm.")
    random.seed(1701)
    np.random.seed(1701)
    config = Path(episode.config)
    occupancy_digest, label_digest, action_digest = (hashlib.sha256() for _ in range(3))
    # Đếm bước và tính tổng điểm, tiện nghi, năng lượng, carbon theo khung.
    by_phase = np.zeros((len(PHASES), 5))
    score = total_empty = selected_empty = selected_occupied = 0
    started = time.perf_counter()
    with chdir(STARTER):
        env = evaluate.load_hybrid_environment(config)
        env.metrics_path = None
        env._occupancy_normalization_constant = 125.0
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, config.parent)
        policy = simulations_policy(episode, arm)(meta, spec)
        occupancy = env.building._occupancy
        rooms = tuple(zone.zone_id for zone in env.building.zones)
        hvac = env.building.simulator.hvac
        room_by_vav = {vav: index for index, room in enumerate(rooms) for vav in hvac.get_vav_ids_for_zone(room)}
        order = [room_by_vav[zone] for zone in policy.zone_ids]
        relaxed = np.zeros(len(rooms), bool)
        labels = None
        response = None
        calculate = env.get_reward_info_and_response

        def record_reward():
            nonlocal labels, response
            # Chỉ đọc trạng thái đã được simulator tính, như bộ ghi P1.
            if occupancy._occupancy_cache_key != (interval_start, env.building.current_timestamp):
                raise ValueError("Nhãn không khớp khoảng thời gian chấm.")
            states = occupancy._zone_occupants
            labels = np.array([sum(person._occupancy_state == OccupancyStateEnum.WORK for person in states[room])
                               for room in rooms], dtype=np.uint8)
            info, response = calculate()
            return info, response

        env.get_reward_info_and_response = record_reward
        occupancy._random_state.seed(episode.seed)
        obs, _ = env.reset()
        initial = hashlib.sha256(obs.tobytes()).hexdigest()
        start = env.building.current_timestamp
        for step in range(episode.steps):
            interval_start = env.building.current_timestamp
            local = interval_start if interval_start.tz is None else interval_start.tz_convert(occupancy.time_zone)
            minute = local.hour * 60 + local.minute
            action = evaluate.validate_action(policy.get_action(obs), spec)
            if arm != "base":
                relaxed[order] = policy.relaxed
            for value in action.values():
                action_digest.update(value.tobytes())
            labels = response = None
            obs, reward, terminal, truncated, _ = env.step(action)
            if response is None or labels is None:
                raise ValueError("Simulator chưa trả chỉ số ở bước chấm.")
            parts = (-.6 * response.normalized_productivity_regret, .2 * response.normalized_energy_cost,
                     .2 * response.normalized_carbon_emission)
            if not np.isclose(sum(parts), -reward, atol=1.e-8, rtol=1.e-6):
                raise ValueError(f"Điểm thành phần không khớp tại bước {step}.")
            if (terminal or truncated) and step + 1 < episode.steps:
                raise ValueError(f"Kịch bản kết thúc trước {episode.steps} bước.")
            occupied = labels.sum() > 0
            phase = phase_index(minute, occupied)
            by_phase[phase] += (1, -reward, *parts)
            if phase == 0 and occupied:
                empty = labels == 0
                total_empty += int(empty.sum())
                selected_empty += int((relaxed & empty).sum())
                selected_occupied += int((relaxed & ~empty).sum())
            occupancy_digest.update(np.float64(response.total_occupancy).tobytes())
            label_digest.update(labels.tobytes())
            score -= float(reward)
        if (env.building.current_timestamp - start).total_seconds() != episode.steps * 300:
            raise ValueError("Kịch bản không khớp horizon yêu cầu.")

    return dict(episode=asdict(episode), arm=arm, fingerprint=key, initial_sha=initial,
                occupancy_sha=occupancy_digest.hexdigest(), labels_sha=label_digest.hexdigest(),
                action_sha=action_digest.hexdigest(), score=score / episode.steps,
                phases={name: dict(zip(("steps", "score_sum", "comfort_sum", "energy_sum", "carbon_sum"), row))
                        for name, row in zip(PHASES, by_phase, strict=True)},
                empty=total_empty, detected=selected_empty, wrong=selected_occupied,
                recovery_steps=getattr(policy, "recovery_steps", 0),
                disabled_reason=getattr(policy, "disabled_reason", None), seconds=time.perf_counter() - started)


def historical(episode):
    if episode.suite == "p40":
        base = p40_path(episode.case, "base", episode.steps, episode.seed)
        detect = p40_path(episode.case, "detect:1.5", episode.steps, episode.seed)
    else:
        base, detect = (p45_path(episode.case, episode.seed, arm) for arm in ("base", "1.5"))
    return read_json(base), read_json(detect), detect


def check_reference(episode, arm, result):
    _, old, snapshot = historical(episode)
    if arm == "19":
        if not np.isclose(result["score"], old["score"], atol=1.e-12, rtol=0):
            raise ValueError(f"Đối chứng 1,5 K không tái lập điểm {episode.case}.")
        if episode.suite == "p45":
            for field in ("initial_sha", "occupancy_sha", "action_sha"):
                if result[field] != old[field]:
                    raise ValueError(f"Đối chứng không tái lập {field} ở {episode.case}, seed {episode.seed}.")
    if episode.suite == "p40":
        with np.load(snapshot.with_suffix(".npz"), allow_pickle=False) as data:
            if hashlib.sha256(data["labels"].tobytes()).hexdigest() != result["labels_sha"]:
                raise ValueError(f"Nhãn ghép cặp khác bản P4.0 ở {episode.case}.")


def run_batch(episodes, arms, workers, *, check_old=False):
    hashes = source_hashes()
    pending = []
    for arm in arms:
        for episode in episodes:
            key = identity(episode, arm, hashes)
            output = episode.path(arm)
            if output.is_file() and read_json(output).get("fingerprint") == key:
                continue
            pending.append((episode, arm, key))
    print(f"Còn {len(pending)} lượt cần chạy với mã và mô hình hiện tại.", flush=True)
    active = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while pending or active:
            if pending:
                episode, arm, key = pending[0]
                rooms = room_count(Path(episode.config).parent / "zone_map.npy")
                required = (768 + max(1300, 18 * rooms)) * MIB
                if not active:
                    wait_for_memory(required)
                cap = 2 if rooms > 100 or any(row[3] > 100 for row in active.values()) else workers
                if len(active) < cap and memory_available() >= required:
                    payload = json.dumps(dict(episode=asdict(episode), arm=arm, key=key, check_old=check_old))
                    command = [sys.executable, "-X", "utf8", "-m", __spec__.name, "--worker", payload]
                    active[pool.submit(subprocess.run, command, cwd=ROOT, check=True)] = (episode, arm, key, rooms)
                    pending.pop(0)
                    # Cho Windows cấp RAM của lượt vừa mở trước khi mở lượt tiếp.
                    time.sleep(4)
            if active:
                finished, _ = wait(active, timeout=8, return_when=FIRST_COMPLETED)
                for future in finished:
                    future.result()
                    episode, arm, _, _ = active.pop(future)
                    print(f"Đã lưu {episode.case}, seed {episode.seed}, {arm}. Còn {len(pending) + len(active)}.", flush=True)
    return hashes


def pairs_for(episodes, reference, candidate):
    paired = []
    for episode in episodes:
        base, result = (read_json(episode.path(arm)) for arm in (reference, candidate))
        if any(base[key] != result[key] for key in ("episode", "initial_sha", "occupancy_sha", "labels_sha")):
            raise ValueError(f"Kịch bản, quan sát đầu hoặc lịch người không khớp ở {episode.case}.")
        paired.append((episode, base, result))
    return paired


def summarize_p46(episodes, hashes):
    results = {}
    for arm in ARMS.keys() - {"19"}:
        rows = []
        for episode, base, candidate in pairs_for(episodes, "19", arm):
            cold, _, _ = historical(episode)
            rows.append(dict(case=episode.case, suite=episode.suite, seed=episode.seed, climate=episode.climate,
                             relative=candidate["score"] / base["score"] - 1,
                             cold_relative=candidate["score"] / cold["score"] - 1,
                             phases={phase: (candidate["phases"][phase]["score_sum"]
                                             - base["phases"][phase]["score_sum"]) / episode.steps
                                     for phase in PHASES},
                             recovery_steps=candidate["recovery_steps"]))
        extra = float(np.mean([row["relative"] for row in rows]))
        atlanta = [row for row in rows if row["case"].startswith("building_0855/atlanta_")]
        if len(atlanta) != 2:
            raise ValueError("Phải chấm đủ hai lượt Atlanta trên building_0855.")
        results[arm] = dict(relative=extra, atlanta_ok=all(row["cold_relative"] <= 0 for row in atlanta),
                            passed=extra <= -MIN_EXTRA_GAIN and all(row["cold_relative"] <= 0 for row in atlanta),
                            rows=rows)
    eligible = [arm for arm in ARMS if arm != "19" and results[arm]["passed"]]
    selected = min(eligible, key=lambda arm: results[arm]["relative"], default="19")
    write_json(RUN / "p4_6.json", dict(selected=selected, hashes=hashes, threshold=MIN_EXTRA_GAIN, results=results))
    print(f"P4.6 đã chấm đủ {len(episodes)} cặp; chọn lịch {selected}.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--worker")
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--case")
    args = parser.parse_args()
    if args.worker:
        item = json.loads(args.worker)
        episode, arm = Episode(**item["episode"]), item["arm"]
        row = simulate(episode, arm, item["key"])
        if item["check_old"]:
            check_reference(episode, arm, row)
        write_json(episode.path(arm), row)
        return
    episodes = [row for row in recovery_episodes() if args.case in (None, row.case)]
    hashes = run_batch(episodes, ("19",) if args.reference_only else tuple(ARMS), args.workers, check_old=True)
    if not args.reference_only and args.case is None:
        summarize_p46(episodes, hashes)


if __name__ == "__main__":
    main()
