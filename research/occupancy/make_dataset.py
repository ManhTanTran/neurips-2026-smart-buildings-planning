"""Chuẩn bị kịch bản, đo 8 lượt và tạo tập dữ liệu P2 có thể chạy tiếp."""

import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import ctypes
from ctypes import wintypes
from dataclasses import dataclass, asdict
from datetime import datetime
from functools import lru_cache
import hashlib
import inspect
import json
import math
import msvcrt
from pathlib import Path
import random
import shutil
from statistics import median
import subprocess
import sys
import time

import numpy as np
from scipy.ndimage import label
import yaml

from research.iteration2.prepare_iteration2_scenarios import REQUIRED, check_config, digest

from .base_policy import COLD_TANK_SOURCE, HOT_LOOP_SHA256, ROOT, STARTER, ColdTankPolicy
from .benchmark_p0 import SCENARIOS, write_atomic, write_json
from .rollout import OUTPUT, run_rollout, save_rollout

RUN = OUTPUT / "p2"
BUILDINGS = OUTPUT / "buildings"
GENERATED_SCENARIOS = RUN / "scenarios"
TRAINING_SET = STARTER / "smart_buildings/training_set.yaml"
CLIMATES = ("atlanta", "denver", "fairbanks", "phoenix", "singapore")
TRAIN_SHIPPED = ("building_train_1", "building_train_2", "building_train_4",
                 "building_train_5", "building_train_7")
SELECTION_SHIPPED = ("building_train_8",)
MODES = ("cold_tank", "random_setback")
STEPS = 2016
MIB = 1024 ** 2
MEMORY_RESERVE = 768 * MIB
FULL_BUDGET_SECONDS = 8 * 3600
REPORT = ROOT / "reports/occupancy/p2.md"
INITIAL_PILOT_SOURCE = "abd759f8c30b9ad408b1ab775abe843a2154571fd27ab60abec9003c9f197532"
INITIAL_PILOT_SEEDS = (52022, 52046)


@dataclass(frozen=True)
class Job:
    split: str
    building: str
    climate: str
    weather: str
    mode: str
    rooms: int
    seed: int

    @property
    def config(self):
        root = SCENARIOS if self.building.startswith("building_train_") else GENERATED_SCENARIOS
        return root / self.building / self.weather / "config.gin"

    @property
    def path(self):
        return RUN / "rollouts" / self.split / f"{self.seed}-{self.building}-{self.weather}-{self.mode}.npz"


def run_generator(module, *args, logfile):
    logfile.parent.mkdir(parents=True, exist_ok=True)
    with logfile.open("ab") as stream:
        subprocess.run([sys.executable, "-X", "utf8", "-m", module, *map(str, args)],
                       cwd=STARTER, stdout=stream, stderr=subprocess.STDOUT, check=True)


@lru_cache(maxsize=None)
def room_count(path):
    return int(label(np.load(path, allow_pickle=False) == 0)[1])


def select_generated(start, count, keep, group):
    from smart_buildings.smart_control.utils.scenario_generator import (
        _create_floor_plan_generator, scenario_config_from_dict,
    )

    receipt = RUN / f"buildings-{group}.json"
    if not receipt.exists():
        logfile = RUN / f"buildings-{group}.log"
        previous_log = logfile.read_text(encoding="utf-8", errors="replace") if logfile.exists() else ""
        if "Done. Wrote" not in previous_log:
            run_generator("smart_buildings.run_floor_generator", "--start-seed", start,
                          "--count", count, "--no-pdf", "--output-dir", BUILDINGS,
                          logfile=logfile)
        candidates = []
        for seed in range(start, start + count):
            path = BUILDINGS / f"building_{seed:04d}.yaml"
            if not path.is_file():
                continue
            config = scenario_config_from_dict(yaml.safe_load(path.read_text(encoding="utf-8")))
            random.seed(seed)
            np.random.seed(seed)
            generator = _create_floor_plan_generator(config.floor_plan)
            generator.generate()
            candidates.append((generator.get_num_rooms(), path.stem, digest(path)))
        # Ưu tiên dưới 110 phòng, lấy đều trên dải kích thước trong nhóm này.
        candidates.sort()
        compact = [item for item in candidates if item[0] < 110]
        eligible = compact if len(compact) >= keep else candidates[:keep]
        if len(eligible) < keep:
            raise ValueError(f"Nhóm {group} chỉ có {len(eligible)} tòa hợp lệ, cần {keep}.")
        indices = np.linspace(0, len(eligible) - 1, keep, dtype=int)
        write_json(receipt, [eligible[index] for index in indices])
    selected = json.loads(receipt.read_text(encoding="utf-8"))
    for _, name, sha in selected:
        if digest(BUILDINGS / f"{name}.yaml") != sha:
            raise ValueError(f"YAML tòa đã đổi sau khi chọn: {name}.")
    return {name: rooms for rooms, name, _ in selected}


def plan_jobs():
    pairs = yaml.safe_load(TRAINING_SET.read_text(encoding="utf-8"))["scenarios"]
    weather_by_building = {(pair["building"], pair["weather"].rsplit("_", 1)[0]): pair["weather"]
                           for pair in pairs}
    weathers = {climate: sorted({weather for (_, region), weather in weather_by_building.items()
                                 if region == climate}) for climate in CLIMATES}
    jobs = []
    for split, originals, new, per_climate in (
        ("train", TRAIN_SHIPPED, select_generated(800, 40, 12, "train"), 32),
        ("selection", SELECTION_SHIPPED, select_generated(850, 15, 4, "selection"), 8),
    ):
        rooms = dict(new)
        for name in originals:
            weather = weather_by_building[name, CLIMATES[0]]
            rooms[name] = room_count(SCENARIOS / name / weather / "zone_map.npy")
        buildings = (*originals, *new)
        for index, climate in enumerate(CLIMATES):
            for slot in range(per_climate):
                building = buildings[(slot + index) % len(buildings)]
                weather = weather_by_building.get((building, climate))
                if weather is None:
                    options = weathers[climate]
                    weather = options[(index + slot) % len(options)]
                jobs.append(Job(split, building, climate, weather, MODES[(slot + index) % 2],
                                rooms[building], 52000 + len(jobs)))
    return jobs


def prepare_cases(jobs):
    pending = {}
    cases = {(job.building, job.weather): job for job in jobs}
    for (building, weather), job in cases.items():
        if job.config.is_relative_to(GENERATED_SCENARIOS) and not all(
                (job.config.parent / name).is_file() for name in REQUIRED):
            pending.setdefault(building, []).append(weather)
    for building, weathers in pending.items():
        run_generator("smart_buildings.run_scenario_generator", "--buildings", BUILDINGS / f"{building}.yaml",
                      "--weathers", *sorted(weathers), "--output-dir", GENERATED_SCENARIOS,
                      logfile=RUN / "scenarios.log")
    for (building, weather), job in cases.items():
        if job.config.is_relative_to(GENERATED_SCENARIOS):
            check_config(job.config, building, weather)
        actual = room_count(job.config.parent / "zone_map.npy")
        if actual != job.rooms:
            raise ValueError(f"Số phòng {building}/{weather} khác kế hoạch: {actual} thay vì {job.rooms}.")


class RandomSetbackPolicy(ColdTankPolicy):
    def __init__(self, meta, spec, seed):
        self.rng = np.random.default_rng(np.random.SeedSequence([61003, seed]))
        self.perturbed_zone_steps = 0
        self.setback = None
        super().__init__(meta, spec)

    def _band(self, obs, temperature):
        low, high, comfort = super()._band(obs, temperature)
        minute = round(self._hour(obs) * 60)
        if not 780 <= minute < 1140:
            self.setback = None
            return low, high, comfort
        if self.setback is None:
            count = int(self.rng.uniform(0, 0.6) * self.n_zones)
            selected = self.rng.choice(self.n_zones, size=count, replace=False)
            self.setback = np.zeros(self.n_zones)
            self.setback[selected] = self.rng.uniform(1.0, 4.0, count)
        self.perturbed_zone_steps += int(np.count_nonzero(self.setback))
        return low - self.setback, high + self.setback, comfort


def memory_available():
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD),
                    *[(key, ctypes.c_uint64) for key in ("physical", "available", "pagefile",
                                                        "pagefile_free", "virtual", "virtual_free", "extended")]]

    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("Không đọc được RAM trống trên Windows.")
    return status.available


def peak_working_set():
    class ProcessMemory(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("faults", wintypes.DWORD),
                    *[(key, ctypes.c_size_t) for key in ("peak_working_set", "working_set", "peak_paged",
                                                        "paged", "peak_nonpaged", "nonpaged", "pagefile",
                                                        "peak_pagefile")]]

    status = ProcessMemory()
    status.length = ctypes.sizeof(status)
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    counters = ctypes.windll.psapi.GetProcessMemoryInfo
    counters.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD)
    if not counters(kernel.GetCurrentProcess(), ctypes.byref(status), status.length):
        raise OSError("Không đọc được RAM đỉnh của lượt mô phỏng.")
    return status.peak_working_set


def job_key(job, runner_sha=None):
    case_sha = [digest(job.config.parent / name) for name in REQUIRED]
    weather_config = STARTER / "smart_buildings/weather" / f"{job.weather}.yaml"
    weather_csv = yaml.safe_load(weather_config.read_text(encoding="utf-8"))["weather_csv"]
    if runner_sha is None:
        source = inspect.getsource(RandomSetbackPolicy) + inspect.getsource(worker)
        runner_sha = hashlib.sha256(source.encode("utf-8")).hexdigest()
    inputs = [asdict(job), STEPS, case_sha, digest(weather_config.parent / weather_csv), HOT_LOOP_SHA256,
              COLD_TANK_SOURCE, runner_sha, digest(Path(__file__).with_name("rollout.py"))]
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode("utf-8")).hexdigest()


def load_receipt(job, *, validate_arrays=False):
    with np.load(job.path, allow_pickle=False) as data:
        fingerprints = [job_key(job)]
        # Hai mẫu thử dùng cùng cách mô phỏng, trước khi sửa bộ lập lịch RAM.
        if job.seed in INITIAL_PILOT_SEEDS:
            fingerprints.append(job_key(job, INITIAL_PILOT_SOURCE))
        if str(data["job_key"]) not in fingerprints or int(data["steps"]) != STEPS:
            raise ValueError(f"Dữ liệu đã lưu khác cấu hình: {job.path.name}.")
        if int(data["occ_seed"]) != job.seed or data["labels"].shape != (STEPS, job.rooms):
            raise ValueError(f"Seed hoặc số phòng không khớp: {job.path.name}.")
        if validate_arrays:
            labels = data["labels"]
            if int(labels.max()) > 2 or not np.array_equal(data["num_occupants"][1:], labels[:-1].sum(axis=1)):
                raise ValueError(f"Nhãn hoặc độ trễ tổng người sai: {job.path.name}.")
            for column in data.files:
                values = data[column]
                if values.dtype.kind == "f" and not np.isfinite(values).all():
                    raise ValueError(f"NaN hoặc vô cực: {job.path.name}/{column}.")
        return dict(asdict(job), seconds=float(data["elapsed_s"]), peak_bytes=int(data["peak_bytes"]),
                    file_bytes=job.path.stat().st_size, path=job.path.relative_to(RUN).as_posix())


def worker(job):
    start = time.perf_counter()
    policy = None

    def factory(meta, spec):
        nonlocal policy
        policy = (ColdTankPolicy(meta, spec) if job.mode == "cold_tank"
                  else RandomSetbackPolicy(meta, spec, job.seed))
        return policy

    data = run_rollout(job.config, job.seed, STEPS, policy_type=factory)
    data.update(job_key=job_key(job), elapsed_s=time.perf_counter() - start, peak_bytes=peak_working_set(),
                split=job.split, mode=job.mode, building=job.building, weather=job.weather, climate=job.climate,
                perturbed_zone_steps=getattr(policy, "perturbed_zone_steps", 0))
    save_rollout(job.path, data)
    # Sau khi nén có thể cần thêm bộ nhớ. Ghi đỉnh RAM thực của toàn tiến trình
    # vào receipt nhỏ, không cần nén lại cả tệp dữ liệu.
    result = load_receipt(job)
    result.update(peak_bytes=peak_working_set(), seconds=time.perf_counter() - start)
    write_json(job.path.with_suffix(".json"), result)


def run_job(job):
    receipt_path = job.path.with_suffix(".json")
    if not (job.path.is_file() and receipt_path.is_file()):
        log_path = RUN / "logs" / f"{job.seed}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("ab") as stream:
            subprocess.run([sys.executable, "-X", "utf8", "-m", "research.occupancy.make_dataset",
                            "--worker", json.dumps(asdict(job))], cwd=ROOT, stdout=stream,
                           stderr=subprocess.STDOUT, check=True)
    data = load_receipt(job)
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if any(data[key] != receipt[key] for key in (*asdict(job), "file_bytes", "path")):
        raise ValueError(f"Receipt không khớp lượt {job.seed}.")
    return receipt


def pilot_jobs(jobs):
    # Hai tòa nhỏ nhất, hai lớn nhất và các tòa còn lại theo khí hậu, chia đều policy.
    selected, names = [], set()
    strata = (("train", 1), ("train", -1), ("selection", 1), ("selection", -1),
              ("train", 1), ("train", -1), ("train", 1), ("selection", -1))
    for index, (split, order) in enumerate(strata):
        climate = CLIMATES[index % len(CLIMATES)]
        mode = MODES[index % 2]
        choices = [job for job in jobs if job.split == split and job.climate == climate and job.mode == mode
                   and job.building not in names]
        choice = min(choices, key=lambda job: (order * job.rooms, job.seed))
        names.add(choice.building)
        selected.append(choice)
    return selected


def reduced_jobs(jobs):
    selected = []
    for split, limit in (("train", 8), ("selection", 2)):
        for climate in CLIMATES:
            for mode in MODES:
                candidates = [job for job in jobs if (job.split, job.climate, job.mode) == (split, climate, mode)]
                candidates.sort(key=lambda job: (job.rooms, job.seed))
                selected.extend(candidates[:limit])
    return selected


def estimated_peak(rooms, pilot):
    for ceiling in (40, 79, 100, math.inf):
        if rooms <= ceiling:
            candidates = [row["peak_bytes"] for row in pilot if rooms - 12 <= row["rooms"] <= ceiling]
            if candidates:
                return math.ceil(max(candidates) * 1.15)
    return math.ceil(max((row["peak_bytes"] for row in pilot), default=1200 * MIB) * 1.15)


def batch_settings(jobs, pilot):
    idle = memory_available()
    limits = {False: 4, True: 2}
    seconds = {key: median([row["seconds"] for row in pilot if (row["rooms"] > 100) == key]
                           or [row["seconds"] for row in pilot]) for key in (False, True)}

    def capacity(queue):
        largest_by_group = {key: max((job.rooms for job in queue if (job.rooms > 100) == key), default=0)
                            for key in limits}
        return {key: max(1, min(limits[key], (idle - MEMORY_RESERVE) // estimated_peak(rooms, pilot)))
                if rooms else 0 for key, rooms in largest_by_group.items()}

    def estimate(queue):
        return sum(sum((job.rooms > 100) == key and not job.path.is_file() for job in queue)
                   * seconds[key] / max(1, caps[key]) for key in caps)

    caps = capacity(jobs)
    full_estimate = estimate(jobs)
    reason = None
    if full_estimate > FULL_BUDGET_SECONDS:
        jobs = reduced_jobs(jobs)
        caps = capacity(jobs)
        reason = "Dự kiến vượt 8 giờ với số worker khả dụng. Dùng phương án 100 lượt, ưu tiên tòa nhỏ."
    disk_budget = max(row["file_bytes"] for row in pilot) * len(jobs) * 2
    if shutil.disk_usage(RUN).free < disk_budget:
        raise RuntimeError("Dung lượng đĩa trống không đủ theo số đo tệp .npz lượt thử.")
    return jobs, caps, {"target": len(jobs), "full_estimate_hours": full_estimate / 3600,
                        "batch_estimate_hours": estimate(jobs) / 3600, "fallback_reason": reason,
                        "workers_small": caps[False], "workers_large": caps[True], "idle_bytes": idle}


def wait_for_memory(required):
    free = memory_available()
    if free < required:
        print(f"Chờ RAM trống: hiện {free / MIB:.0f} MiB, cần {required / MIB:.0f} MiB.", flush=True)
    while free < required:
        time.sleep(15)
        free = memory_available()


def run_batch(jobs, pilot, caps):
    # Mỗi subprocess giữ một simulator độc lập. Chạy nhóm lớn riêng để
    # không vượt giới hạn hai tiến trình khi có tòa trên 100 phòng.
    done = [run_job(job) for job in jobs if job.path.is_file() and job.path.with_suffix(".json").is_file()]
    finished_seeds = {row["seed"] for row in done}
    for large in (False, True):
        pending = [job for job in jobs if (job.rooms > 100) == large and job.seed not in finished_seeds]
        if not pending:
            continue
        with ThreadPoolExecutor(max_workers=caps[large]) as pool:
            active = set()
            while pending or active:
                # Chỉ khởi động một worker mỗi vòng, cho máy kịp ghi nhận
                # bộ nhớ đã cấp trước khi mở worker tiếp theo.
                required = MEMORY_RESERVE + estimated_peak(pending[0].rooms, pilot) if pending else 0
                if pending and not active:
                    wait_for_memory(required)
                if pending and len(active) < caps[large] and memory_available() >= required:
                    job = pending.pop(0)
                    active.add(pool.submit(run_job, job))
                    print(f"Mở lượt {job.seed} {job.building}/{job.weather} ({job.rooms} phòng).", flush=True)
                if active:
                    complete, active = wait(active, timeout=8, return_when=FIRST_COMPLETED)
                    for future in complete:
                        row = future.result()
                        done.append(row)
                        print(f"Đã lưu {len(done)}/{len(jobs)} lượt. Seed {row['seed']}, "
                              f"{row['seconds']:.1f} giây, {row['peak_bytes'] / MIB:.0f} MiB.", flush=True)
    return done


def verify_batch(jobs, results):
    if len(results) != len(jobs) or len({row["seed"] for row in results}) != len(jobs):
        raise ValueError("Số lượt hợp lệ hoặc seed duy nhất không khớp kế hoạch.")
    for job in jobs:
        load_receipt(job, validate_arrays=True)
    target = {200: (32, 8), 100: (16, 4)}[len(jobs)]
    for split, expected in zip(("train", "selection"), target, strict=True):
        for climate in CLIMATES:
            for mode in MODES:
                count = sum((job.split, job.climate, job.mode) == (split, climate, mode) for job in jobs)
                if count != expected // 2:
                    raise ValueError(f"Phân bổ {split}/{climate}/{mode} lệch kế hoạch ({count}).")
    if {job.building for job in jobs if job.split == "train"} & {
            job.building for job in jobs if job.split == "selection"}:
        raise ValueError("Hai tập có tòa nhà trùng nhau.")


def report(pilot, decision=None, results=None):
    lines = ["# P2 — Tạo dữ liệu có nhãn", "",
             f"Mỗi lượt mô phỏng 7 ngày ({STEPS} bước). RAM đỉnh là working set của tiến trình Windows.", "",
             "| Seed | Kịch bản | Phòng | Policy | Giây | RAM đỉnh (MiB) |", "| ---: | --- | ---: | --- | ---: | ---: |"]
    for row in pilot:
        lines.append(f"| {row['seed']} | {row['building']}/{row['weather']} | {row['rooms']} | {row['mode']} | "
                     f"{row['seconds']:.1f} | {row['peak_bytes'] / MIB:.0f} |")
    if decision is not None:
        lines.extend(["", f"Chọn chạy {decision['target']} lượt. Số worker tối đa theo số đo là "
                      f"{decision['workers_small']} với tòa tối đa 100 phòng và "
                      f"{decision['workers_large']} với tòa trên 100 phòng.",
                      f"Ước tính {decision['batch_estimate_hours']:.1f} giờ cho các lượt còn lại. "
                      f"RAM trống tại lúc quyết định là {decision['idle_bytes'] / MIB:.0f} MiB. "
                      f"Dự trữ {MEMORY_RESERVE / MIB:.0f} MiB cho hệ thống."])
        if decision["fallback_reason"]:
            lines.append(decision["fallback_reason"])
    if results is not None:
        train = sum(row["split"] == "train" for row in results)
        lines.extend(["", f"Đã xác minh {len(results)} lượt hợp lệ, gồm {train} lượt huấn luyện và "
                      f"{len(results) - train} lượt chọn mô hình. Đủ 5 khí hậu, cân bằng hai policy, "
                      "không có NaN hoặc vô cực và nhãn khớp độ trễ quan sát."])
    write_atomic(REPORT, "\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    parser.add_argument("--pilot-only", action="store_true", help="Dừng sau 8 lượt thử.")
    args = parser.parse_args()
    if args.worker is not None:
        worker(Job(**json.loads(args.worker)))
        return
    RUN.mkdir(parents=True, exist_ok=True)
    with (RUN / "driver.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Đã có tiến trình P2 đang chạy.") from exc
        jobs = plan_jobs()
        write_json(RUN / "plan.json", [asdict(job) for job in jobs])
        pilots = pilot_jobs(jobs)
        prepare_cases(pilots)
        pilot = []
        for job in pilots:
            if not (job.path.is_file() and job.path.with_suffix(".json").is_file()):
                wait_for_memory(MEMORY_RESERVE + estimated_peak(job.rooms, pilot))
            print(f"Chạy thử {len(pilot) + 1}/8: {job.building}/{job.weather}, {job.rooms} phòng, {job.mode}.",
                  flush=True)
            row = run_job(job)
            load_receipt(job, validate_arrays=True)
            pilot.append(row)
            write_json(RUN / "pilot.json", pilot)
            report(pilot)
            print(f"Đã đo: {row['seconds']:.1f} giây, RAM đỉnh {row['peak_bytes'] / MIB:.0f} MiB.", flush=True)
        if args.pilot_only:
            return
        decision_path, batch_path = RUN / "decision.json", RUN / "batch.json"
        if decision_path.is_file() and batch_path.is_file():
            decision = json.loads(decision_path.read_text(encoding="utf-8"))
            chosen = [Job(**job) for job in json.loads(batch_path.read_text(encoding="utf-8"))]
            expected = {200: jobs, 100: reduced_jobs(jobs)}.get(decision["target"])
            if chosen != expected:
                raise ValueError("Danh sách lượt đã khóa không khớp cấu hình P2 hiện tại.")
            caps = {False: decision["workers_small"], True: decision["workers_large"]}
        else:
            chosen, caps, decision = batch_settings(jobs, pilot)
            write_json(decision_path, decision)
            write_json(batch_path, [asdict(job) for job in chosen])
        report(pilot, decision)
        print(f"Chọn chạy {decision['target']} lượt. Ước tính còn {decision['batch_estimate_hours']:.1f} giờ.",
              flush=True)
        prepare_cases(chosen)
        result = run_batch(chosen, pilot, caps)
        verify_batch(chosen, result)
        write_json(RUN / "verified.json", {"completed_at": datetime.now().astimezone().isoformat(),
                                          "decision": decision, "rollouts": sorted(result, key=lambda row: row['seed'])})
        report(pilot, decision, result)
        print(f"P2 hoàn tất. Đã xác minh {len(result)} lượt.", flush=True)


if __name__ == "__main__":
    main()
