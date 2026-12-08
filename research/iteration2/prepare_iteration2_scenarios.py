"""Tạo và kiểm tra kịch bản từ split Iteration 2 đã niêm phong."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
DATA = ROOT / "experiments/research-iteration-2/scenario-preflight-v1"
SPLIT = ROOT / "configs/research_iteration_2/splits-v2.yaml"
REQUIRED = ("config.gin", "floor_plan.npy", "zone_map.npy")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_config(config, building, weather):
    text = config.read_text(encoding="utf-8")
    # GIN interprets backslashes in Windows strings as escape sequences.
    # Normalize only the file bindings emitted by the scenario generator.
    path_binding = re.compile(
        r"^(weather_csv_path|floor_plan_filepath|zone_map_filepath|metrics_path)\s*=\s*(['\"])(.+)\2$",
        re.MULTILINE,
    )
    bindings = {match[1]: match[3].replace("\\", "/") for match in path_binding.finditer(text)}
    for key, filename in (("floor_plan_filepath", "floor_plan.npy"), ("zone_map_filepath", "zone_map.npy")):
        if Path(bindings[key]).resolve() != (config.parent / filename).resolve():
            raise ValueError(f"Binding {key} trỏ ngoài kịch bản {building}/{weather}.")
    weather_yaml = STARTER / "smart_buildings/weather" / f"{weather}.yaml"
    weather_config = yaml.safe_load(weather_yaml.read_text(encoding="utf-8"))
    weather_file = weather_yaml.parent / weather_config["weather_csv"]
    if (STARTER / bindings["weather_csv_path"]).resolve() != weather_file.resolve():
        raise ValueError(f"Kịch bản {building}/{weather} trỏ nhầm file thời tiết.")
    normalized = path_binding.sub(lambda m: f"{m[1]} = {m[2]}{bindings[m[1]]}{m[2]}", text)
    if normalized != text:
        config.write_text(normalized, encoding="utf-8", newline="\n")


def prepare(group, subset):
    checksum = digest(SPLIT)
    if checksum != SPLIT.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("SHA-256 split v2 không khớp.")
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
    pairs = split["splits"][group][subset]
    suffix = f"{group.lower()}_{subset}"
    receipt = DATA / f"scenario_receipt_{suffix}.json"
    previous = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else None
    scenario_root = DATA / "scenarios"
    pending = {}
    for pair in pairs:
        building, weather = pair.split("/")
        source = DATA / "buildings" / f"{building}.yaml"
        if digest(source) != split["building_yaml_sha256"][building]:
            raise ValueError(f"SHA-256 geometry đã đổi: {building}")
        weather_yaml = STARTER / "smart_buildings/weather" / f"{weather}.yaml"
        weather_config = yaml.safe_load(weather_yaml.read_text(encoding="utf-8"))
        for path in (weather_yaml, weather_yaml.parent / weather_config["weather_csv"]):
            if digest(path) != split["source_sha256"][path.relative_to(ROOT).as_posix()]:
                raise ValueError(f"Nguồn thời tiết đã đổi: {path}")
        folder = scenario_root / pair
        present = [name for name in REQUIRED if (folder / name).is_file()]
        if not present and previous is None:
            pending.setdefault(source, []).append(weather)
        elif len(present) != len(REQUIRED):
            raise ValueError(f"Kịch bản thiếu artifact tại {folder}.")
    for source, weathers in pending.items():
        print(f"Tạo {source.stem}: {', '.join(weathers)}", flush=True)
        subprocess.run(
            [sys.executable, "-m", "smart_buildings.run_scenario_generator",
             "--buildings", str(source), "--weathers", *weathers, "--output-dir", str(scenario_root)],
            cwd=STARTER, check=True,
        )
    artifacts = {}
    for pair in pairs:
        folder = scenario_root / pair
        if previous is None:
            check_config(folder / "config.gin", *pair.split("/"))
        artifacts[pair] = {name: digest(folder / name) for name in REQUIRED}
    result = {"split_sha256": checksum, "group": group, "subset": subset, "scenarios": artifacts}
    if previous is not None and previous != result:
        raise ValueError(f"Artifact đã đổi sau khi chốt {receipt}.")
    if previous is None:
        temporary = receipt.with_suffix(".tmp")
        temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(receipt)
    print(f"Đã kiểm {len(artifacts)} kịch bản {group}/{subset}.", flush=True)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", required=True, choices=("D2", "D3", "D4", "D5"))
    parser.add_argument("--subset", default="pairs")
    args = parser.parse_args()
    prepare(args.group, args.subset)


if __name__ == "__main__":
    main()
