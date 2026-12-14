"""Khôi phục dữ liệu theo manifest và biên nhận của dự án."""
from hashlib import sha256
import json
from pathlib import Path
import random
import re
import shutil

import yaml

from . import t6

ROOT = Path(__file__).resolve().parent
MANIFEST_PATH = ROOT / "t6_synthetic_manifest.json"
if not MANIFEST_PATH.exists():
    MANIFEST_PATH = ROOT.parents[2] / "reports/tracks/t6_synthetic_manifest.json"
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf8"))
TRAIN = {r["case"]: r for r in t6.training_set(MANIFEST)}
SCREEN = ["building_1010/phoenix_3", "building_1011/singapore_3",
          "building_1012/atlanta_3", "building_1015/minneapolis_2"]
assert len(TRAIN) == 10 and set(SCREEN) <= TRAIN.keys() and "building_1014/fairbanks_1" in TRAIN


def verify(path, expected):
    if t6.file_sha(path) != expected and sha256(path.read_bytes().replace(b"\n", b"\r\n")).hexdigest() != expected:
        raise ValueError(f"SHA khác manifest T6 tại {path}")


def prepare(case, starter, work):
    from smart_buildings.run_floor_generator import build_config, draw_materials
    from smart_buildings.smart_control.utils.config_generator import generate_config
    from smart_buildings.smart_control.utils.scenario_generator import (
        generate_scenario_from_config, load_scenario_from_parts)

    public = starter / "smart_buildings"
    for name, expected in MANIFEST["weather_inputs"].items():
        verify(public / name, expected)
    row = TRAIN[case]
    building, weather = case.split("/")
    seed = row["seed"]
    seeds = list(range(1000, 1032))
    rng = random.Random(int.from_bytes(sha256(repr(seeds).encode()).digest()[:8], "big"))
    material = list(draw_materials(rng, len(seeds)))[seeds.index(seed)]
    if row["geometry_profile"] == "default":
        raw = build_config(seed, building, "composite", material)
    else:
        raw = generate_config(name=building, seed=seed, building_shape="composite", **t6.TRAIN_SCALE)
        raw["materials"] = material
    path = work / "buildings" / (building + ".yaml")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf8")
    verify(path, row["building_sha256"])
    config = load_scenario_from_parts(str(path), str(public / "weather" / (weather + ".yaml")),
                                      output_base_dir=str(work / "scenarios"))
    folder = Path(generate_scenario_from_config(config)["output_dir"])
    gin = folder / "config.gin"
    keys = ("weather_csv_path", "floor_plan_filepath", "zone_map_filepath", "metrics_path")
    lines = gin.read_text(encoding="utf8").splitlines()
    gin.write_text("\n".join(x.replace(chr(92), "/") if x.startswith(keys) else x for x in lines)
                   + "\n", encoding="utf8")
    t6.verify_scenario(folder, public / "weather", weather, 2016)
    if t6.scenario_hashes(folder) != row["hashes"]:
        raise ValueError(f"Sai kịch bản T6 {case}: {t6.scenario_hashes(folder)}")
    return gin


def dev_cases(source):
    split = source / "configs/research_iteration_2/splits-v2.yaml"
    verify(split, MANIFEST["split_sha256"])
    groups = t6.read_yaml(split)["splits"]
    data = source / "experiments/research-iteration-2/scenario-preflight-v1"
    jobs = {}
    for group in ("D2", "D3", "D4"):
        receipt = json.loads((data / f"scenario_receipt_{group.lower()}_pairs.json").read_text(encoding="utf8"))
        assert receipt["split_sha256"] == MANIFEST["split_sha256"] and receipt["group"] == group
        for case in groups[group]["pairs"]:
            if group == "D2" or case in t6.DEV_EXTRA:
                folder = data / "scenarios" / case
                hashes = receipt["scenarios"][case]
                assert set(hashes) == {"config.gin", "floor_plan.npy", "zone_map.npy"}
                for name, expected in hashes.items():
                    verify(folder / name, expected)
                jobs[case] = folder
    assert len(jobs) == 14 and len(groups["D2"]["pairs"]) == 8
    return jobs


def relocate(folder, target):
    target.mkdir(parents=True, exist_ok=True)
    text = (folder / "config.gin").read_text(encoding="utf8")
    for key, name in [("zone_map_filepath", "zone_map.npy"), ("floor_plan_filepath", "floor_plan.npy"),
                      ("metrics_path", "metrics")]:
        text = re.sub(rf"(?m)^{key}\s*=.*$", f'{key} = "{(target / name).as_posix()}"', text)
    for name in ("zone_map.npy", "floor_plan.npy", "config.yaml"):
        if (folder / name).exists():
            shutil.copyfile(folder / name, target / name)
    path = target / "config.gin"
    path.write_text(text, encoding="utf8")
    return path
