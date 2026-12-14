"""Đóng băng split Iteration 2 từ lịch sử và dữ liệu starter kit."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = Path("starter-kit/smart_buildings")
SOURCES = {
    "public": DATA / "training_set.yaml",
    "m4": Path("experiments/controllers/hybrid-m4-grouped-holdout-v1/manifest.json"),
    "p5": Path("configs/validation_folds_v1.yaml"),
    "p6": Path("experiments/model/dynamics-p6-v1/manifest.json"),
    "runtime": Path("reports/research_iteration_2/r0_1/runtime_manifest.json"),
}
# Giữ các strip khác nhau giữa các split và đa dạng hóa khí hậu trong D5.
GROUPS = {
    "D2": ([600, 601, 602, 603], ["atlanta_4", "minneapolis_4"], 8),
    "D3": (list(range(610, 620)), ["denver_1", "phoenix_7", "minneapolis_5"], 30),
    "D4": (list(range(630, 636)), ["fairbanks_6", "minneapolis_6", "singapore_2"], 18),
    "D5": (
        list(range(650, 656)),
        ["atlanta_7", "denver_4", "minneapolis_7", "minneapolis_8", "singapore_5"],
        30,
    ),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pair(row: dict) -> str:
    return f"{row['building']}/{row['weather']}"


def load(root: Path, path: Path):
    return yaml.safe_load((root / path).read_text(encoding="utf-8"))


def verify_intervals(windows: dict[str, dict]) -> None:
    for a, b in itertools.combinations(windows, 2):
        left, right = windows[a], windows[b]
        if left["weather_csv"] != right["weather_csv"]:
            continue
        starts = sorted(datetime.fromisoformat(w["start_timestamp"]) for w in (left, right))
        if starts[1] - starts[0] < timedelta(days=30):
            raise ValueError(f"Hai đoạn thời tiết trùng thời gian: {a}, {b}")


def build(root: Path) -> dict:
    records = {name: load(root, path) for name, path in SOURCES.items()}
    historic = {
        "D0": sorted(pair(row) for row in records["public"]["scenarios"]),
        "D1": sorted(row["scenario"] for row in records["m4"]["scenario_inventory"]),
        "P6": sorted({pair(row) for row in records["p6"]["scenarios"]}),
        "R0_1": sorted(row["id"] for row in records["runtime"]["checks"]["scenarios"]),
    }
    transfer = records["p5"]["final_transfer_check"]
    historic["P5_transfer"] = [f"building_{transfer['building_seed']:04d}/{transfer['weather']}"]
    if len(set(historic["D0"])) != 30 or len(set(historic["D1"])) != 18:
        raise ValueError("Thiếu cặp lịch sử D0/D1.")
    used_pairs = set(itertools.chain.from_iterable(historic.values()))
    used_strips = {entry.split("/")[1] for entry in used_pairs}
    used_seeds = {500, 503}
    for building in {entry.split("/")[0] for entry in used_pairs}:
        if match := re.fullmatch(r"building_(\d+)", building):
            used_seeds.add(int(match[1]))

    splits = {}
    seen_seeds, seen_strips, seen_pairs = set(used_seeds), set(used_strips), set(used_pairs)
    for name, (seeds, strips, expected) in GROUPS.items():
        pairs = [f"building_{seed:04d}/{strip}" for seed in seeds for strip in strips]
        if len(pairs) != expected or len(set(pairs)) != expected:
            raise ValueError(f"Sai số cặp hoặc trùng cặp trong {name}.")
        if seen_seeds.intersection(seeds) or seen_strips.intersection(strips) or seen_pairs.intersection(pairs):
            raise ValueError(f"Trùng seed, đoạn thời tiết hoặc cặp trong {name}.")
        seen_seeds.update(seeds)
        seen_strips.update(strips)
        seen_pairs.update(pairs)
        splits[name] = {
            "building_seeds": seeds,
            "weather_strips": strips,
            "pairs": pairs,
        }
    splits["D3"]["r2_subset"] = splits["D3"]["pairs"][:12]
    splits["D3"]["r7_subset"] = [splits["D3"]["pairs"][i] for i in (12, 16)]
    splits["D4"]["r6_subset"] = splits["D4"]["pairs"][:12]
    splits["D4"]["r7_subset"] = [splits["D4"]["pairs"][i] for i in (12, 16, 17)]
    windows = {
        strip: load(root, DATA / "weather" / f"{strip}.yaml")
        for strip in sorted(seen_strips)
    }
    verify_intervals(windows)
    data_files = {
        DATA / "weather" / f"{strip}.yaml" for strip in windows
    } | {DATA / "weather" / window["weather_csv"] for window in windows.values()}
    return {
        "schema_version": 1,
        "split_id": "iteration-2-building-and-weather-strip-v1",
        "source_sha256": {p.as_posix(): sha256(root / p) for p in sorted(set(SOURCES.values()) | data_files)},
        "historical_pairs": historic,
        "historical_or_rejected_seeds": sorted(used_seeds),
        "weather_isolation": "distinct_30_day_windows_and_building_seeds",
        "unseen_station_claim": False,
        "geometry_preflight": "pending_before_scored_runs",
        "splits": splits,
        "protocol": {
            "steps_per_episode": 8640,
            "minutes_per_step": 5,
            "score": "mean(abs(total_reward / 8640))",
            "primary_min_relative_improvement": 0.05,
            "p90_max_relative_regression": 0.05,
            "worst_max_relative_regression": 0.10,
            "max_candidate_episodes": {"R2": 138, "R3": 168, "R4": 120, "R5": 128, "R6": 48, "R7": 22, "R8": 60},
            "max_baseline_reruns_r3_r5": 168,
            "max_r7_training_transitions": 100000,
            "default_workers": 2,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    data = yaml.safe_dump(build(ROOT), sort_keys=False, allow_unicode=True).encode("utf-8")
    digest = hashlib.sha256(data).hexdigest()
    sidecar = output.with_suffix(".sha256")
    expected_files = {output: data, sidecar: f"{digest}  {output.name}\n".encode("ascii")}
    for path, content in expected_files.items():
        if path.exists() and path.read_bytes() != content:
            raise SystemExit(f"Tệp đã khóa có nội dung khác: {path}. Hãy tạo phiên bản mới.")
    output.parent.mkdir(parents=True, exist_ok=True)
    for path, content in expected_files.items():
        if not path.exists():
            path.write_bytes(content)
    print(f"Đã kiểm tra split D2–D5. SHA-256 {digest}")


if __name__ == "__main__":
    main()
