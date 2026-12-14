"""Lập kế hoạch hoặc chạy CMA-ES lượt 3 trên tập tòa sinh T6."""

import argparse
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

from .generate_t6 import DATA, MANIFEST, ROOT, WINTER_STRIPS, file_sha, read_yaml, scenario_hashes, write_json

OUT = ROOT / "experiments/energy/cma-v16"
PEOPLE_SEEDS = (73001, 73002)
CMA_SEED = 73013
PARTS = ("comfort", "energy", "carbon")
CLIMATE_COUNTS = {"atlanta": 1, "denver": 1, "fairbanks": 3, "minneapolis": 1, "phoenix": 2, "singapore": 2}
WINTER_SHARE = 0.40
COMFORT_LIMIT = 0.25
BUDGET_HOURS = 24


@dataclass(frozen=True)
class Job:
    case: str
    climate: str
    steps: int
    seed: int

    @property
    def config(self):
        return DATA / "scenarios" / self.case / "config.gin"

    @property
    def key(self):
        return f"{self.case.replace('/', '__')}-{self.seed}"


def winter_case(case):
    return case.split("/")[1] in WINTER_STRIPS


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def checksum(data):
    return sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def freeze(path, data):
    if not path.exists():
        write_json(path, data)
    elif read_json(path) != data:
        raise ValueError(f"Dữ liệu đã khóa khác tại {path}.")


@contextmanager
def exclusive(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as err:
            raise RuntimeError(f"Một tiến trình T6 khác đang giữ {path.name}.") from err
        yield


def training_set(manifest):
    chosen = []
    for climate, count in CLIMATE_COUNTS.items():
        candidates = [row for row in manifest["synthetic"] if row["climate"] == climate]
        if climate in ("fairbanks", "minneapolis"):
            candidates = [row for row in candidates if winter_case(row["case"])]
        elif climate != "singapore":
            candidates = [row for row in candidates if row["start"][5:7] not in ("12", "01", "02")]
        candidates.sort(key=lambda row: (row["rooms"], row["seed"]))
        if len(candidates) < count:
            raise ValueError(f"Thiếu tòa huấn luyện khí hậu {climate}.")
        # Trải đều theo số phòng, ưu tiên dải thời tiết chưa chọn ở từng khí hậu.
        available = list(enumerate(candidates))
        used = set()
        for slot in range(count):
            center = (slot + 0.5) * len(candidates) / count - 0.5
            i, row = min(available, key=lambda item: (item[1]["case"].split("/")[1] in used,
                                                       abs(item[0] - center), item[0]))
            available.remove((i, row))
            used.add(row["case"].split("/")[1])
            chosen.append(row)
    return chosen


def training_jobs(days):
    if days not in range(7, 11):
        raise ValueError("Cửa sổ phải dài 7–10 ngày.")
    manifest = read_json(MANIFEST)
    selected = training_set(manifest)
    starter = starter_root()
    snapshot = starter / ".t6-starter-commit"
    if os.name != "nt" and snapshot.is_file():
        starter_commit = snapshot.read_text(encoding="utf-8").strip()
    else:
        starter_commit = subprocess.check_output(
            ["git", "-C", str(starter), "rev-parse", "HEAD"], text=True,
        ).strip()
    if starter_commit != manifest["starter_commit"]:
        raise ValueError("Commit starter kit không khớp nguồn sinh tòa.")
    public = starter / "smart_buildings"
    for name, expected in manifest["weather_inputs"].items():
        if file_sha(public / name) != expected:
            raise ValueError(f"Nguồn thời tiết đã đổi: {name}.")
    for row in selected:
        case = row["case"]
        building = case.split("/")[0]
        folder = DATA / "scenarios" / case
        if (row["hashes"] != scenario_hashes(folder)
                or row["building_sha256"] != file_sha(DATA / "buildings" / f"{building}.yaml")
                or days > read_yaml(folder / "config.yaml")["simulation"]["num_days_in_episode"]):
            raise ValueError(f"Kịch bản đã đổi hoặc thiếu thời lượng: {case}.")
    return [Job(row["case"], row["climate"], days * 288, seed) for row in selected for seed in PEOPLE_SEEDS]


def starter_root():
    from smart_buildings import __file__ as package_path

    return Path(package_path).resolve().parents[1]


def winter_weights(rows):
    # Chuẩn hóa theo điểm nền đã đo, để các dải mùa đông đóng góp đúng 40% điểm nền.
    winter = sum(row["score"] for row in rows if winter_case(row["case"]))
    other = sum(row["score"] for row in rows if not winter_case(row["case"]))
    if not winter > 0 or not other > 0:
        raise ValueError("Điểm nền của hai nhóm khí hậu phải dương.")
    # Giữ thang điểm trung bình gốc dù đổi tỷ trọng.
    average = (winter + other) / len(rows)
    return [average * (WINTER_SHARE / winter if winter_case(row["case"])
                       else (1 - WINTER_SHARE) / other) for row in rows]


def score(reference, candidate):
    weights = winter_weights(reference)
    base, raw, penalty, violations = 0., 0., 0., 0
    for left, right, weight in zip(reference, candidate, weights, strict=True):
        fields = ("case", "climate", "steps", "seed", "initial_sha", "occupancy_sha")
        if any(left[field] != right[field] for field in fields):
            raise ValueError(f"Cặp huấn luyện khác nguồn hoặc seed ở {left['case']}.")
        comfort, energy, carbon = (right["parts"][name] - left["parts"][name] for name in PARTS)
        excess = comfort - COMFORT_LIMIT * max(0., -(energy + carbon))
        base += weight * left["score"]
        raw += weight * right["score"]
        if excess > 1e-12:
            violations += 1
            penalty += weight * (max(abs(left["score"]), 1e-6) + 10 * excess)
    return dict(loss=raw + penalty, score=raw, baseline=base, penalty=penalty, violations=violations)


def parameter_space(parent, path):
    bounds = read_json(path)
    if not isinstance(bounds, dict) or not 6 <= len(bounds) <= 10:
        raise ValueError("Cần 6–10 tham số đã chọn qua phân tích độ nhạy.")
    for name, (lo, hi) in bounds.items():
        center = getattr(parent, name, None)
        if (not name.isidentifier() or name.startswith("_") or type(center) not in (int, float)
                or not all(math.isfinite(x) for x in (lo, hi, center)) or not lo < hi or not lo <= center <= hi
                or (type(center) is int and (int(lo) != lo or int(hi) != hi))):
            raise ValueError(f"Tham số hoặc giới hạn không hợp lệ: {name}.")
    return dict(sorted(bounds.items()))


def parameters(parent, bounds, vector):
    values = {}
    for (name, (lo, hi)), x in zip(bounds.items(), vector, strict=True):
        value = max(lo, min(hi, float(lo + x * (hi - lo))))
        values[name] = round(value) if type(getattr(parent, name)) is int else value
    return values


def registry_base(base):
    from hvac.registry import policy_type, read_history

    if not base.startswith("hvac:") or base == "hvac:v16":
        raise ValueError("Dùng --base hvac:<phiên_bản> đã được chủ dự án chỉ định.")
    if not any(row["id"] == "v6_preflush" or row["folder"] == "v6_preflush"
               for row in read_history()["versions"]):
        raise ValueError("Worktree chưa có nền chung v6_preflush trong registry. Chưa chấm.")
    return policy_type(base.removeprefix("hvac:"))


def run_one(job, base, params):
    parent = registry_base(base)
    # Tái sử dụng bộ đo dự án. Starter kit được đọc từ checkout cài trong môi trường Python.
    from . import breakdown
    if os.name == "nt":
        from research.occupancy.make_dataset import wait_for_memory

        while True:
            wait_for_memory(4 * 1024 ** 3)
            if other_simulators() < 3:
                break
            print("Chờ còn chỗ trong giới hạn ba tiến trình mô phỏng.", flush=True)
            time.sleep(20)
    else:
        wait_for_linux_memory(4 * 1024 ** 3)
    policy = type("V16Policy", (parent,), params) if params else parent
    breakdown.STARTER = starter_root()
    trace, metadata = breakdown.run(job.config, job.steps, job.seed, policy)
    parts = {name: float(trace[name].mean()) for name in PARTS}
    return dict(case=job.case, climate=job.climate, steps=job.steps, seed=job.seed,
                score=float(trace["score"].mean()), parts=parts,
                **{key: metadata[key] for key in ("initial_sha", "action_sha", "occupancy_sha", "seconds")})


def other_simulators():
    # Đếm tiến trình Python thực thi, bỏ qua tiến trình chuyển tiếp của môi trường ảo.
    script = r"""
    $workers = @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^pythonw?([0-9.]*)\.exe$' -and $_.CommandLine -match '\S'
    })
    $workers | Where-Object {
        $_.ProcessId -ne __PID__ -and $_.CommandLine -notmatch 'research\.energy\.tune_v16 (worker|fit)|research\.energy\.run_t6_train' -and
        $_.CommandLine -match '(simulat|rollout|benchmark|evaluate|tune_|easy_split|research\.energy\.|research\.occupancy\.)' -and
        $_.ProcessId -notin $workers.ParentProcessId
    } | Measure-Object | Select-Object -ExpandProperty Count
    """
    command = script.replace("__PID__", str(os.getpid()))
    return int(subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True).strip())


def verify_cached(row, job, token):
    expected = dict(case=job.case, climate=job.climate, steps=job.steps, seed=job.seed, fingerprint=token)
    if (any(row[key] != value for key, value in expected.items())
            or not math.isclose(row["score"], sum(row["parts"][k] for k in PARTS), abs_tol=1e-8)):
        raise ValueError(f"Kết quả lưu sai nguồn hoặc không hợp lệ: {job.key}.")
    return row


def wait_for_linux_memory(required):
    while True:
        with Path("/proc/meminfo").open(encoding="ascii") as stream:
            available = next(int(line.split()[1]) * 1024 for line in stream if line.startswith("MemAvailable:"))
        cgroup = Path("/sys/fs/cgroup")
        if (cgroup / "memory.max").is_file():
            limit = (cgroup / "memory.max").read_text(encoding="ascii").strip()
            if limit != "max":
                available = min(available, int(limit) - int((cgroup / "memory.current").read_text(encoding="ascii")))
        if available >= required:
            return
        print(f"Chờ RAM trống: hiện {available / 2**20:.0f} MiB, cần {required / 2**20:.0f} MiB.", flush=True)
        time.sleep(30)


def batch(folder, label, base, params, jobs):
    spec = dict(base=base, params=params)
    freeze(folder / "candidates" / (label + ".json"), spec)
    output = []
    for job in jobs:
        result_path = folder / "train" / label / (job.key + ".json")
        token = checksum([folder.name, spec, job.key])
        if not result_path.exists():
            env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
                       WRAPT_DISABLE_EXTENSIONS="true")
            command = [sys.executable, "-X", "utf8", "-B", "-m", __spec__.name,
                       "worker", str(folder), label, job.key]
            deadline = env.get("T6_SESSION_DEADLINE")
            timeout = max(0, float(deadline) - time.time()) if deadline else None
            try:
                subprocess.run(command, env=env, cwd=ROOT, check=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                print("Đã hết thời gian phiên. Biên nhận hoàn chỉnh được giữ để chạy tiếp.", flush=True)
                raise SystemExit(75) from None
        output.append(verify_cached(read_json(result_path), job, token))
    return output


def worker(folder, label, key):
    from hvac.registry import source_sha

    plan = read_json(folder / "manifest.json")
    if (checksum(plan) != folder.name or plan["runner_sha256"] != file_sha(Path(__file__))
            or plan["breakdown_sha256"] != file_sha(Path(__file__).with_name("breakdown.py"))
            or plan["synthetic_sha256"] != file_sha(MANIFEST)
            or plan["base_source_sha256"] != source_sha(plan["base"].removeprefix("hvac:"))):
        raise ValueError("Kế hoạch không khớp khóa thư mục thí nghiệm.")
    spec = read_json(folder / "candidates" / (label + ".json"))
    if spec["base"] != plan["base"]:
        raise ValueError("Ứng viên dùng bản nền khác kế hoạch.")
    jobs = [Job(**row) for row in plan["jobs"]]
    job = next(job for job in jobs if job.key == key)
    target = folder / "train" / label / (key + ".json")
    token = checksum([folder.name, spec, job.key])
    with exclusive(OUT / "simulation.lock"):
        if target.exists():
            verify_cached(read_json(target), job, token)
            return
        row = run_one(job, spec["base"], spec["params"])
        freeze(target, dict(row, fingerprint=token))
    print(f"Đã chấm {label}, {job.case}, seed {job.seed} trong {row['seconds']:.0f} giây.", flush=True)


def fit(args):
    from hvac.registry import source_sha

    parent = registry_base(args.base)
    if args.cma_vendor:
        sys.path.insert(0, str(args.cma_vendor.resolve()))
    import cma
    bounds = parameter_space(parent, args.bounds)
    jobs = training_jobs(args.days)
    fit_count = 1 + args.generations * args.population
    estimate = args.seconds_per_case * len(jobs) * fit_count / 3600
    if estimate > BUDGET_HOURS:
        raise ValueError(f"Dự kiến {estimate:.2f} giờ, vượt trần {BUDGET_HOURS} giờ.")
    base_source = source_sha(args.base.removeprefix("hvac:"))
    plan = dict(base=args.base, base_source_sha256=base_source, cma_version=cma.__version__,
                days=args.days, jobs=[asdict(job) for job in jobs], bounds=bounds, seed=CMA_SEED,
                generations=args.generations, population=args.population,
                synthetic_sha256=file_sha(MANIFEST), runner_sha256=file_sha(Path(__file__)),
                breakdown_sha256=file_sha(Path(__file__).with_name("breakdown.py")))
    folder = OUT / checksum(plan)
    freeze(folder / "manifest.json", plan)
    print(f"Dự kiến {estimate:.2f} giờ cho {fit_count * len(jobs)} lượt train. Thư mục {folder}.", flush=True)
    reference = batch(folder, "base", args.base, {}, jobs)
    measured = sum(row["seconds"] for row in reference) * fit_count / 3600
    if measured > BUDGET_HOURS:
        raise ValueError(f"Nền đo thực suy ra {measured:.2f} giờ. Giảm số thế hệ hoặc quần thể.")
    best = dict(label="base", params={}, **score(reference, reference))
    start = [(getattr(parent, name) - lo) / (hi - lo) for name, (lo, hi) in bounds.items()]
    strategy = cma.CMAEvolutionStrategy(start, .16, {"bounds": [0., 1.], "seed": CMA_SEED,
                                                      "popsize": args.population, "verbose": -9,
                                                      "verb_disp": 0, "verb_log": 0})
    history = []
    # Tái phát ask/tell bằng seed và kết quả từng lượt lưu nguyên tử, kể cả thế hệ dở.
    for generation in range(1, args.generations + 1):
        sample = strategy.ask()
        results = []
        for i, vector in enumerate(sample, 1):
            label = f"g{generation:02d}-{i:02d}"
            params = parameters(parent, bounds, vector)
            rows = batch(folder, label, args.base, params, jobs)
            result = dict(label=label, params=params, **score(reference, rows))
            results.append(result)
            if result["violations"] == 0 and result["loss"] < best["loss"]:
                best = result
        strategy.tell(sample, [result["loss"] for result in results])
        history.append(results)
        write_json(folder / "progress.json", dict(generation=generation, best=best, history=history))
        print(f"Thế hệ {generation}/{args.generations}. Tốt nhất {best['label']}, "
              f"điểm train {best['score']:.8f}.", flush=True)
    boundary = {name: value for name, value in best["params"].items()
                if min(value - bounds[name][0], bounds[name][1] - value) <= 0.01 * (bounds[name][1] - bounds[name][0])}
    selected = dict(base=args.base, base_source_sha256=base_source, **best, near_bounds=boundary)
    freeze(folder / "train_selection.json", dict(**selected, selection_sha256=checksum(selected)))
    print("Đã lưu lựa chọn train. Cần khóa mã policy v16 cùng tham số trước cổng dev.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", help="Kiểm tra tập train mà không mô phỏng.")
    tune = commands.add_parser("fit", help="Tối ưu sau khi đã xác nhận bản nền và chọn tham số.")
    for command in (plan, tune):
        command.add_argument("--days", type=int, default=8, choices=range(7, 11), help="Số ngày mỗi lượt.")
    tune.add_argument("--base", required=True, help="Bản nền đã được chủ dự án chỉ định, dạng hvac:<phiên_bản>.")
    tune.add_argument("--bounds", required=True, type=Path, help="JSON giới hạn của 6–10 tham số đã sàng độ nhạy.")
    tune.add_argument("--seconds-per-case", required=True, type=float, help="Dự toán giây/lượt có dự phòng.")
    tune.add_argument("--generations", type=int, required=True, help="Số thế hệ.")
    tune.add_argument("--population", type=int, required=True, help="Số ứng viên mỗi thế hệ.")
    tune.add_argument("--cma-vendor", type=Path, help="Thư mục pycma có sẵn nếu môi trường chưa cài gói.")
    job = commands.add_parser("worker", help="Lệnh nội bộ để chấm một lượt.")
    job.add_argument("folder", type=Path)
    job.add_argument("label")
    job.add_argument("key")
    args = parser.parse_args()
    if args.command == "plan":
        jobs = training_jobs(args.days)
        for case, count in Counter(job.case for job in jobs).items():
            print(f"{case}. {count} seed người.")
        print(f"{len(jobs)} lượt mỗi ứng viên, {args.days * 288} bước/lượt. "
              f"Tỷ trọng điểm nền của các dải mùa đông {WINTER_SHARE:.0%}.")
    elif args.command == "worker":
        worker(args.folder, args.label, args.key)
    else:
        if (not math.isfinite(args.seconds_per_case) or args.seconds_per_case <= 0
                or args.generations < 1 or args.population < 4):
            parser.error("Cần dự toán dương, ít nhất một thế hệ và quần thể từ bốn ứng viên.")
        with exclusive(OUT / "fit.lock"):
            fit(args)


if __name__ == "__main__":
    main()
