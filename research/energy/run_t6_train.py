"""Sàng độ nhạy và chạy train T6, tiếp tục từ biên nhận khi chạy lại."""

import argparse
from dataclasses import asdict
from pathlib import Path

from hvac.registry import source_sha
from . import tune_v16 as tune

BASE = "hvac:v20"
DAYS = 7
# Bước và biên giữ nguyên đơn vị của tham số, sót lại khoảng đệm cho các chốt an toàn.
PROBES = {
    "BASE_MARGIN": (.01, .02, .20),
    "MARGIN_SIGMA": (.20, .5, 4.),
    "COMFORT_W_PER_K": (4000., 15000., 90000.),
    "ELECTRIC_WEIGHT": (.15, 1., 3.),
    "LEAD_BASE_HOURS": (1 / 12, .05, .75),
    "LEAD_HOURS_PER_K": (.02, .04, .22),
    "HOT_WATER_ACTIVE": (1., 322., 342.),
    "DISTURBANCE_RATE": (.04, .2, .98),
    "GAIN_RATE": (.005, .005, .10),
    "WINDOW_HOURS": (1 / 12, 3., 4.),
    "WARM_MARGIN_K": (.10, .35, 1.15),
    "OAT_ADVANTAGE_K": (.15, .55, 1.45),
}


def screen():
    jobs = tune.training_jobs(DAYS)
    chosen = ("building_1014/fairbanks_1", "building_1017/phoenix_4")
    jobs = [tune.Job(j.case, j.climate, 1440, j.seed)
            for j in jobs if j.case in chosen and j.seed == tune.PEOPLE_SEEDS[0]]
    if len(jobs) != len(chosen):
        raise ValueError("Thiếu cặp Fairbanks lạnh và Phoenix nóng để sàng.")
    plan = dict(base=BASE, base_source_sha256=source_sha("v20"), probes={k: list(v) for k,v in PROBES.items()},
                jobs=[asdict(job) for job in jobs], synthetic_sha256=tune.file_sha(tune.MANIFEST),
                runner_sha256=tune.file_sha(Path(tune.__file__)),
                breakdown_sha256=tune.file_sha(Path(__file__).with_name("breakdown.py")),
                screening_sha256=tune.file_sha(Path(__file__)))
    folder = tune.OUT / "sensitivity" / tune.checksum(plan)
    tune.freeze(folder / "manifest.json", plan)
    baseline = tune.batch(folder, "base", BASE, {}, jobs)
    parent = tune.registry_base(BASE)
    rows = []
    for name, (step, lo, hi) in PROBES.items():
        center = getattr(parent, name)
        variants = {}
        for label, direction in (("minus", -1), ("plus", 1)):
            value = center + direction * step
            if not lo <= value <= hi:
                raise ValueError(f"Bước {label} của {name} vượt biên cho phép.")
            results = tune.batch(folder, f"{name}-{label}", BASE, {name: value}, jobs)
            effects = []
            for ref, new in zip(baseline, results, strict=True):
                if any(ref[key] != new[key] for key in ("initial_sha", "occupancy_sha")):
                    raise ValueError(f"Cặp sàng khác nguồn ở {new['case']}.")
                effects.append(dict(case=new["case"], delta=new["score"] / ref["score"] - 1.,
                                    parts={k:new["parts"][k] - ref["parts"][k] for k in tune.PARTS}))
            variants[label] = dict(value=value, effects=effects)
        magnitude = sum(max(abs(variants[label]["effects"][i]["delta"]) for label in variants)
                        for i in range(len(jobs))) / len(jobs)
        rows.append(dict(parameter=name, baseline=center, step=step, magnitude=magnitude, directions=variants))
    ordered = sorted(rows, key=lambda row: (-row["magnitude"], row["parameter"]))
    selected = [row["parameter"] for row in ordered[:8]]
    for row in ordered:
        row["selected"] = row["parameter"] in selected
    bounds_path = folder / "bounds.json"
    tune.freeze(bounds_path, {name: list(PROBES[name][1:]) for name in selected})
    tune.freeze(folder / "summary.json", dict(ranking=ordered, baseline=baseline,
               reason="Xếp theo trung bình hai tòa của |mức đổi điểm| lớn nhất ở hai hướng. Chọn tám tham số đầu."))
    return folder, bounds_path, baseline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cma-vendor", required=True, type=Path)
    args = parser.parse_args()
    with tune.exclusive(tune.OUT / "stage_b_train.lock"):
        folder, bounds, baseline = screen()
        # Hai ca sàng gồm cả tòa train lớn nhất. Dùng tốc độ chậm hơn, cộng đệm 15%.
        seconds = max(row["seconds"] / row["steps"] for row in baseline) * DAYS * 288 * 1.15
        available = int(24 * 3600 // (seconds * len(tune.training_jobs(DAYS)))) - 1
        designs = [(3, 8), (3, 6), (2, 8), (2, 6), (2, 4), (1, 6), (1, 4)]
        feasible = [(g, n) for g, n in designs if g * n <= available]
        if not feasible:
            print("Dự toán bảo thủ vượt 24 giờ kể cả cấu hình tối thiểu. Cần đo thông lượng nền trên đủ 10 tòa.", flush=True)
            raise SystemExit(2)
        fit_path = folder / "fit_plan.json"
        if fit_path.exists():
            fit_plan = tune.read_json(fit_path)
        else:
            generations, population = feasible[0]
            fit_plan = dict(days=DAYS, generations=generations, population=population, seconds_per_case=seconds)
            tune.freeze(fit_path, fit_plan)
        args = argparse.Namespace(base=BASE, bounds=bounds, cma_vendor=args.cma_vendor, **fit_plan)
        with tune.exclusive(tune.OUT / "fit.lock"):
            tune.fit(args)


if __name__ == "__main__":
    main()
