"""Chuẩn bị đầu vào theo manifest T6 hoặc biên nhận dev riêng."""
from hashlib import sha256
import json
from pathlib import Path
import random
import re
import shutil

import yaml

from research.energy import generate_t6 as gen

MANIFEST = json.loads(gen.MANIFEST.read_text(encoding="utf8"))
SCREEN = ("building_1010/phoenix_3", "building_1011/singapore_3",
          "building_1012/atlanta_3", "building_1015/minneapolis_2")
TRAIN = (*SCREEN, "building_1007/denver_3", "building_1014/fairbanks_1",
         "building_1021/fairbanks_2", "building_1008/fairbanks_2",
         "building_1017/phoenix_4", "building_1005/singapore_1")
EXTRA = ("building_0610/phoenix_7", "building_0611/phoenix_7", "building_0630/fairbanks_6",
         "building_0631/fairbanks_6", "building_0610/denver_1", "building_0630/singapore_2")
ROWS = {r["case"]: r for r in MANIFEST["synthetic"]}
assert len(set(TRAIN)) == 10 and set(TRAIN) <= ROWS.keys()
DATA = gen.ROOT / "data_v23c_lead"


def verify_text(path, expected):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if expected not in {sha256(raw).hexdigest(), sha256(raw.replace(b"\n", b"\r\n")).hexdigest()}:
        raise ValueError(f"Sai SHA của {path}")


def prepare(case, starter):
    from smart_buildings.run_floor_generator import build_config, draw_materials
    from smart_buildings.smart_control.utils.config_generator import generate_config
    from smart_buildings.smart_control.utils.scenario_generator import (
        load_scenario_from_parts, generate_scenario_from_config,
    )
    public = starter / "smart_buildings"
    row = ROWS[case]
    seed = row["seed"]
    building, weather = case.split("/")
    rng = int.from_bytes(sha256(repr(list(gen.SEEDS)).encode()).digest()[:8], "big")
    material = list(draw_materials(random.Random(rng), len(gen.SEEDS)))[gen.SEEDS.index(seed)]
    if row["geometry_profile"] == "default":
        raw = build_config(seed, building, "composite", material)
    else:
        raw = generate_config(name=building, seed=seed, building_shape="composite", **gen.TRAIN_SCALE)
        raw["materials"] = material
    DATA.mkdir(exist_ok=True)
    path = DATA / (building + ".yaml")
    path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf8")
    verify_text(path, row["building_sha256"])
    weather_dir = public / "weather"
    folder = DATA / case
    if not (folder / "config.gin").exists():
        cfg = load_scenario_from_parts(str(path), str(weather_dir / (weather + ".yaml")),
                                       output_base_dir=str(DATA))
        generate_scenario_from_config(cfg)
    gin = folder / "config.gin"
    keys = ("weather_csv_path", "floor_plan_filepath", "zone_map_filepath", "metrics_path")
    lines = gin.read_text(encoding="utf8").splitlines()
    gin.write_text("\n".join(line.replace(chr(92), "/") if line.startswith(keys) else line
                             for line in lines) + "\n", encoding="utf8", newline="\n")
    gen.verify_scenario(folder, weather_dir, weather, 2016)
    actual = gen.scenario_hashes(folder)
    if actual != row["hashes"]:
        raise ValueError(f"Sai kịch bản {case}, kiểm tra {actual} so với {row['hashes']}")
    return gin


def dev_cases(root):
    split = root / "configs/research_iteration_2/splits-v2.yaml"
    verify_text(split, MANIFEST["split_sha256"])
    groups = gen.read_yaml(split)["splits"]
    src = root / "experiments/research-iteration-2/scenario-preflight-v1"
    result = {}
    for name in ("D2", "D3", "D4"):
        receipt = json.loads((src / f"scenario_receipt_{name.lower()}_pairs.json").read_text())
        if receipt["group"] != name or receipt["split_sha256"] != MANIFEST["split_sha256"]:
            raise ValueError("Sai biên nhận phát triển")
        for case in groups[name]["pairs"]:
            if name != "D2" and case not in EXTRA:
                continue
            dest = DATA / "dev" / case
            dest.mkdir(parents=True, exist_ok=True)
            files = receipt["scenarios"][case]
            if set(files) != {"config.gin", "floor_plan.npy", "zone_map.npy"}:
                raise ValueError("Thiếu tệp kịch bản dev")
            for file, digest in files.items():
                path = src / "scenarios" / case / file
                if gen.file_sha(path) != digest:
                    raise ValueError(f"Sai SHA của {path}")
                shutil.copyfile(path, dest / file)
            gin = dest / "config.gin"
            text = gin.read_text(encoding="utf8")
            for key, file in (("floor_plan_filepath", "floor_plan.npy"),
                              ("zone_map_filepath", "zone_map.npy"), ("metrics_path", "metrics")):
                text = re.sub(f"^{key} = .*", f'{key} = "{(dest / file).as_posix()}"', text, flags=re.M)
            gin.write_text(text, encoding="utf8")
            result[case] = gin
    if len(result) != 14 or not set(EXTRA) <= result.keys():
        raise ValueError("Chưa đủ dev_14")
    return result
