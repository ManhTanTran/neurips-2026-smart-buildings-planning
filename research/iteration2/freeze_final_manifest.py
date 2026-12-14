"""Khóa dữ liệu D5 trước khi có kết quả chọn controller."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import yaml

from freeze_protocol import verify_intervals
from prepare_iteration2_scenarios import DATA, ROOT, SPLIT, STARTER, digest


def pair_groups(split):
    final = split["splits"]["D5"]
    expected = {
        f"building_{seed:04d}/{strip}"
        for seed in final["building_seeds"] for strip in final["weather_strips"]
    }
    if len(set(final["building_seeds"])) != 6 or len(set(final["weather_strips"])) != 5:
        raise ValueError("D5 cần sáu seed và năm đoạn thời tiết khác nhau.")
    if len(final["pairs"]) != 30 or set(final["pairs"]) != expected:
        raise ValueError("D5 cần đúng 30 cặp tích Descartes.")
    previous = {pair for cohort in split["historical_pairs"].values() for pair in cohort}
    previous.update(pair for name in ("D2", "D3", "D4") for pair in split["splits"][name]["pairs"])
    buildings = {pair.split("/")[0] for pair in previous}
    build_final = {pair.split("/")[0] for pair in expected}
    historical_seeds = set(split["historical_or_rejected_seeds"])
    if buildings.intersection(build_final) or historical_seeds.intersection(final["building_seeds"]):
        raise ValueError("Seed D5 đã có trong lịch sử, bị loại hoặc thuộc D2–D4.")
    previous_strips = {pair.split("/")[1] for pair in previous}
    if previous_strips.intersection(final["weather_strips"]):
        raise ValueError("Đoạn thời tiết D5 đã xuất hiện trong lịch sử hoặc D2–D4.")
    return final, previous_strips


def prepare(split_path, receipt_path, scenario_root):
    split_hash = digest(split_path)
    if split_hash != split_path.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("Checksum split không khớp.")
    split = yaml.safe_load(split_path.read_text(encoding="utf-8"))
    final, previous = pair_groups(split)
    weather_sources = {}
    windows = {}
    for strip in sorted(previous | set(final["weather_strips"])):
        path = STARTER / "smart_buildings/weather" / f"{strip}.yaml"
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
        windows[strip] = config
        for dependency in (path, path.parent / config["weather_csv"]):
            key = dependency.relative_to(ROOT).as_posix()
            expected = split["source_sha256"][key]
            if digest(dependency) != expected:
                raise ValueError(f"Sai SHA-256 nguồn thời tiết: {key}")
            if strip in final["weather_strips"]:
                weather_sources[key] = expected
    verify_intervals(windows)
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt["group"] != "D5" or receipt["split_sha256"] != split_hash:
        raise ValueError("Receipt không thuộc D5 của split đã khóa.")
    if set(receipt["scenarios"]) != set(final["pairs"]):
        raise ValueError("Receipt thiếu hoặc thừa ca D5.")
    for pair, artifacts in receipt["scenarios"].items():
        if set(artifacts) != {"config.gin", "floor_plan.npy", "zone_map.npy"}:
            raise ValueError(f"Receipt thiếu artifact {pair}.")
        for name, expected in artifacts.items():
            if digest(scenario_root / pair / name) != expected:
                raise ValueError(f"SHA-256 kịch bản D5 đã đổi: {pair}/{name}")
    known_weather = {windows[s]["weather_csv"] for s in previous}
    final_weather = {windows[s]["weather_csv"] for s in final["weather_strips"]}
    return {
        "schema_version": 1, "task": "R8.1", "group": "D5", "split_sha256": split_hash,
        "scope": "held_out_building_and_weather_time_strip",
        "all_weather_stations_unseen": known_weather.isdisjoint(final_weather),
        "weather_station_count": len(final_weather), "pair_count": 30,
        "steps_per_pair": split["protocol"]["steps_per_episode"],
        "building_seeds": final["building_seeds"], "weather_strips": final["weather_strips"],
        "pairs": final["pairs"], "scenario_source_receipt_sha256": digest(receipt_path),
        "weather_source_sha256": weather_sources,
        "building_geometry_sha256": {
            f"building_{seed:04d}": split["building_yaml_sha256"][f"building_{seed:04d}"]
            for seed in final["building_seeds"]
        },
        "starter_kit_license_sha256": digest(STARTER / "LICENSE"),
        "scenario_artifacts": receipt["scenarios"],
    }


def write_once(path, result):
    file_bytes = yaml.safe_dump(result, sort_keys=False, allow_unicode=True).encode("utf-8")
    value = sha256(file_bytes).hexdigest()
    sidecar = path.with_suffix(".sha256")
    outputs = {path: file_bytes, sidecar: f"{value}  {path.name}\n".encode("ascii")}
    for filename, content in outputs.items():
        if filename.exists() and filename.read_bytes() != content:
            raise ValueError(f"Từ chối đổi manifest final đã khóa: {filename}")
    path.parent.mkdir(parents=True, exist_ok=True)
    for filename, content in outputs.items():
        if not filename.exists():
            filename.write_bytes(content)
    return value


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, default=DATA / "scenario_receipt_d5_pairs.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    finalized = prepare(SPLIT, args.receipt, DATA / "scenarios")
    print(f"Đã khóa D5: {finalized['pair_count']} cặp; SHA-256 {write_once(args.output, finalized)}")


if __name__ == "__main__":
    main()
