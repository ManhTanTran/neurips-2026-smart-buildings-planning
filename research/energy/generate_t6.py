"""Sinh và kiểm tra tập tòa huấn luyện riêng của T6."""

import argparse
from collections import defaultdict
from hashlib import file_digest, sha256
import json
from pathlib import Path
import random
import re
import subprocess
import sys

import numpy as np
from scipy.ndimage import label
import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "experiments/synthetic/t6"
MANIFEST = ROOT / "reports/tracks/t6_synthetic_manifest.json"
SEEDS = tuple(range(1000, 1032))
# Danh sách khóa trong research/ood/prepare_ood_scenarios.py, nhánh feat/ml-hbd-phase0-7.
OOD_WEATHER = frozenset(("minneapolis_1", "fairbanks_3", "minneapolis_4", "denver_1",
                         "minneapolis_7", "phoenix_2", "atlanta_4", "singapore_2"))
WINTER_STRIPS = ("fairbanks_1", "fairbanks_2", "minneapolis_2")
# Chỉ để đối chiếu mảng hình học. Tham số từ _generate_competition_scale_buildings
# của prepare_ood_scenarios.py tại b2598ab, seed và số tòa từ validation_folds.yaml.
OOD_GEOMETRY_RANGES = dict(width=(315, 415), height=(185, 275), num_floors=(2, 3),
                           min_room_size=(25, 35), room_size_span=(11, 16), shape_ratio=(.28, .40),
                           composite_coverage=(.65, .85), composite_style="architectural",
                           num_ahus=(3, 5), occupants_per_zone=(1, 2))
# Dải lấy từ sáu cấu hình building_train có sẵn, dùng lại đúng seed bị loại.
TRAIN_SCALE = dict(width=(318, 430), height=(188, 301), num_floors=(2, 4),
                   min_room_size=(25, 35), room_size_span=(11, 16), shape_ratio=(.28, .40),
                   composite_coverage=(.65, .81), composite_style="architectural",
                   num_ahus=(3, 9), occupants_per_zone=(1, 2))
ARTIFACTS = ("config.gin", "config.yaml", "floor_plan.npy", "zone_map.npy")


def file_sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    text = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)


def read_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def scenario_hashes(folder):
    hashes = {name: file_sha(folder / name) for name in ARTIFACTS[1:]}
    # Khóa nội dung GIN theo thư mục kịch bản, để sinh lại ở worktree đường dẫn khác.
    gin = (folder / "config.gin").read_text(encoding="utf-8")
    for key, name in (("floor_plan_filepath", "floor_plan.npy"), ("zone_map_filepath", "zone_map.npy"),
                      ("metrics_path", "metrics")):
        binding = f'{key} = "{(folder / name).as_posix()}"'
        if binding not in gin.splitlines():
            raise ValueError(f"Binding {key} khác kịch bản tại {folder}.")
        gin = gin.replace(binding, f"{key} = '{name}'")
    # Bản sao YAML chứa output_base_dir tuyệt đối, phần này chỉ định nơi ghi tệp.
    config = read_yaml(folder / "config.yaml")
    del config["output_base_dir"]
    hashes["config.yaml"] = sha256(json.dumps(config, sort_keys=True, default=str).encode()).hexdigest()
    hashes["config.gin"] = sha256(gin.encode()).hexdigest()
    return hashes


def geometry_sha(folder):
    return grid_sha(np.load(folder / "zone_map.npy", allow_pickle=False))


def grid_sha(grid):
    # So mảng theo nội dung, độc lập với header .npy và kiểu số nguyên.
    return sha256(repr(grid.shape).encode() + grid.astype("uint8", copy=False).tobytes()).hexdigest()


def ood_geometry():
    from smart_buildings.smart_control.utils.config_generator import generate_config
    from smart_buildings.smart_control.utils.scenario_generator import (
        _create_floor_plan_generator, scenario_config_from_dict,
    )

    heldout = {}
    for seed in range(500, 550):
        name = f"ood_{seed:04d}"
        raw = generate_config(name=name, seed=seed, building_shape="composite", **OOD_GEOMETRY_RANGES)
        config = scenario_config_from_dict(raw)
        if not meets_minimum_area(raw):
            continue
        random.seed(seed)
        np.random.seed(seed)
        generator = _create_floor_plan_generator(config.floor_plan)
        generator.generate()
        heldout[name] = grid_sha(generator.export_zone_map())
        if len(heldout) == 4:
            return heldout
    raise ValueError("Thiếu hình học đối chiếu của bốn tòa OOD.")


def meets_minimum_area(raw):
    from smart_buildings.smart_control.utils.scenario_generator import (
        check_zone_floor_areas, scenario_config_from_dict,
    )

    try:
        check_zone_floor_areas(scenario_config_from_dict(raw))
    except ValueError as err:
        if "minimum floor area" not in str(err):
            raise
        return False
    return True


def describe(folder, materials, cv_size_cm):
    floor = np.load(folder / "floor_plan.npy", allow_pickle=False)
    zone = np.load(folder / "zone_map.npy", allow_pickle=False)
    gin = (folder / "config.gin").read_text(encoding="utf-8")
    return dict(area_m2=round(float(np.count_nonzero(floor == 0) * (cv_size_cm / 100) ** 2), 2),
                rooms=label(zone == 0)[1], ahus=len(re.findall(r"^ahu_\d+_rooms\s*=", gin, re.M)),
                u_w_m2k=round(materials.facade_u_value, 4),
                capacity_mj_m3k=round(materials.envelope_volumetric_capacity, 4),
                geometry_sha256=geometry_sha(folder))


def verify_scenario(folder, weather_dir, weather, steps):
    config = read_yaml(folder / "config.yaml")
    expected_weather = read_yaml(weather_dir / f"{weather}.yaml")
    if str(config["weather"]["start_timestamp"]) != str(expected_weather["start_timestamp"]):
        raise ValueError(f"Ngày bắt đầu sai tại {folder.name}.")
    if steps > config["simulation"]["num_days_in_episode"] * 288:
        raise ValueError(f"Cấu hình không đủ thời lượng tại {folder.name}.")
    gin = (folder / "config.gin").read_text(encoding="utf-8")
    expected_csv = f"smart_buildings/weather/{expected_weather['weather_csv']}"
    if f"weather_csv_path = '{expected_csv}'" not in gin.splitlines():
        raise ValueError(f"Tệp thời tiết sai tại {folder.name}.")


def generate(starter, source):
    from smart_buildings.run_floor_generator import build_config, draw_materials
    from smart_buildings.smart_control.utils.config_generator import generate_config
    from smart_buildings.smart_control.utils.scenario_generator import (
        CONTROL_VOLUME_CM, generate_scenario_from_config, load_building_config, load_scenario_from_parts,
    )

    public = starter / "smart_buildings"
    official = public / "training_set.yaml"
    official_cases = read_yaml(official)["scenarios"]
    weathers = defaultdict(list)
    shipped_cases = {}
    for row in official_cases:
        weather = row["weather"]
        if weather in OOD_WEATHER:
            raise ValueError(f"Dải train công khai trùng danh sách OOD: {weather}.")
        weathers[weather.rsplit("_", 1)[0]].append(weather)
        shipped_cases.setdefault(row["building"], weather)
    split = source / "configs/research_iteration_2/splits-v2.yaml"
    if file_sha(split) != split.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("SHA-256 split v2 không khớp.")
    split_data = read_yaml(split)
    split_groups = split_data["splits"]
    weathers["minneapolis"] = sorted({weather for case in split_data["historical_pairs"]["D1"]
                                       for building, weather in [case.split("/")]
                                       if building in shipped_cases and weather.startswith("minneapolis_")
                                       and weather not in OOD_WEATHER})
    weathers = {climate: sorted(values) for climate, values in sorted(weathers.items())}
    heldout = {seed for name in ("D2", "D3", "D4", "D5") for seed in split_groups[name]["building_seeds"]}
    if set(SEEDS) & (heldout | set(range(500, 800))):
        raise ValueError("Seed T6 trùng dải đã giữ lại.")
    iteration = source / "experiments/research-iteration-2/scenario-preflight-v1/scenarios"
    if not iteration.is_dir():
        raise FileNotFoundError(f"Thiếu dữ liệu hình học đối chiếu: {iteration}.")
    references = {}
    for path in iteration.glob("*/*/zone_map.npy"):
        building = path.parent.parent.name
        if building not in references:
            references[building] = geometry_sha(path.parent)
    missing = {f"building_{seed:04d}" for seed in heldout} - references.keys()
    if missing:
        raise ValueError(f"Thiếu hình học đối chiếu split v2: {', '.join(sorted(missing))}.")
    ood_references = ood_geometry()
    reference = {grid_sha256: building for building, grid_sha256 in (references | ood_references).items()}

    shipped = []
    for building, weather in sorted(shipped_cases.items()):
        config = load_building_config(str(public / "buildings" / f"{building}.yaml"))
        folder = public / "training_scenarios" / building / weather
        shipped.append(dict(building=building, seed=config.seed, **describe(folder, config.materials, CONTROL_VOLUME_CM)))
    reference.update((row["geometry_sha256"], row["building"]) for row in shipped)

    # Giữ phép bốc vật liệu phân tầng và dải hình học mặc định của lệnh công khai.
    material_seed = int.from_bytes(sha256(repr(list(SEEDS)).encode()).digest()[:8], "big")
    materials = draw_materials(random.Random(material_seed), len(SEEDS))
    rows, skipped = [], []
    climates = tuple(weathers)
    DATA.mkdir(parents=True, exist_ok=True)
    for seed, material in zip(SEEDS, materials, strict=True):
        building = f"building_{seed:04d}"
        raw = build_config(seed, building, "composite", material)
        profile = "default"
        if not meets_minimum_area(raw):
            profile = "train_scale"
            raw = generate_config(name=building, seed=seed, building_shape="composite", **TRAIN_SCALE)
            raw["materials"] = material
            if not meets_minimum_area(raw):
                skipped.append(seed)
                print(f"Bỏ seed {seed} vì cả hai dải sinh có phòng dưới diện tích tối thiểu.", flush=True)
                continue
        climate = climates[len(rows) % len(climates)]
        strips = weathers[climate]
        if climate == "fairbanks":
            cold = [w for w in strips if w in WINTER_STRIPS]
            strips = [*cold, *cold, *(w for w in strips if w not in WINTER_STRIPS)]
        weather = strips[(len(rows) // len(climates)) % len(strips)]
        building_yaml = DATA / "buildings" / f"{building}.yaml"
        building_yaml.parent.mkdir(exist_ok=True)
        building_yaml.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
        weather_dir = public / "weather"
        config = load_scenario_from_parts(str(building_yaml), str(weather_dir / f"{weather}.yaml"),
                                          output_base_dir=str(DATA / "scenarios"))
        result = generate_scenario_from_config(config)
        folder = Path(result["output_dir"])
        gin = folder / "config.gin"
        lines = gin.read_text(encoding="utf-8").splitlines()
        paths = ("weather_csv_path", "floor_plan_filepath", "zone_map_filepath", "metrics_path")
        gin.write_text("\n".join(line.replace("\\", "/") if line.startswith(paths) else line for line in lines) + "\n",
                       encoding="utf-8", newline="\n")
        verify_scenario(folder, weather_dir, weather, 8 * 288)
        stats = describe(folder, config.materials, CONTROL_VOLUME_CM)
        if (stats["rooms"], stats["ahus"]) != (result["num_rooms"], result["num_ahus"]):
            raise ValueError(f"Số phòng hoặc AHU sai ở {building}: {stats}.")
        geometry = stats["geometry_sha256"]
        if geometry in reference:
            raise ValueError(f"Hình học {building} trùng {reference[geometry]}.")
        reference[geometry] = building
        rows.append(dict(seed=seed, case=config.name, climate=climate, geometry_profile=profile,
                         start=str(config.weather.start_timestamp), **stats, building_sha256=file_sha(building_yaml),
                         hashes=scenario_hashes(folder)))
        print(f"Đã sinh {config.name}, {stats['rooms']} phòng, {stats['ahus']} AHU.", flush=True)

    if not 24 <= len(rows) <= 32:
        raise ValueError(f"Chỉ có {len(rows)} tòa hợp lệ trong dải seed yêu cầu.")
    datasets = sorted({row["case"].split("/")[1] for row in rows})
    input_files = {"training_set.yaml": file_sha(official)}
    for name in datasets:
        weather_file = public / "weather" / f"{name}.yaml"
        csv = weather_file.parent / read_yaml(weather_file)["weather_csv"]
        input_files[f"weather/{weather_file.name}"] = file_sha(weather_file)
        key = csv.relative_to(public).as_posix()
        if key not in input_files:
            input_files[key] = file_sha(csv)
    return dict(starter_commit=subprocess.check_output(["git", "-C", str(starter), "rev-parse", "HEAD"],
                                                        text=True).strip(),
                seed_range=[SEEDS[0], SEEDS[-1]], rejected_seeds=skipped, split_sha256=file_sha(split),
                split_geometry_count=len(heldout), ood_geometry_sha256=ood_references, weather_inputs=input_files,
                winter_strips=list(WINTER_STRIPS),
                original=shipped, synthetic=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", required=True, type=Path, help="Đường dẫn checkout starter-kit công khai.")
    parser.add_argument("--source", required=True, type=Path, help="Checkout nguồn có split v2 và hình học dev/D5.")
    args = parser.parse_args()
    starter = args.starter.resolve()
    sys.path.insert(0, str(starter))
    manifest = generate(starter, args.source.resolve())
    write_json(MANIFEST, manifest)
    print(f"Đã xác nhận {len(manifest['synthetic'])} tòa sinh và {len(manifest['original'])} tòa train gốc.")


if __name__ == "__main__":
    main()
