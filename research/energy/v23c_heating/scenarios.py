"""Tái tạo các ca train từ manifest và kiểm tra dữ liệu dev tùy chọn."""
import json
import random
import re
from hashlib import sha256
from pathlib import Path

import yaml
import project as p

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / "manifest.json").read_text("utf8"))
SCREEN = {"building_1010/phoenix_3", "building_1011/singapore_3",
          "building_1014/fairbanks_1", "building_1015/minneapolis_2"}
TRAIN = {r["case"]: r for r in p.training_set(MANIFEST)}
assert len(TRAIN) == 10 and SCREEN | {"building_1014/fairbanks_1"} <= TRAIN.keys()


def check_text(path, expected):
    # Git và trình ghi YAML trên Windows có thể dùng CRLF.
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if expected not in (sha256(data).hexdigest(), sha256(data.replace(b"\n", b"\r\n")).hexdigest()):
        raise ValueError(f"Sai nguồn dữ liệu {path}")


def train_config(case):
    from smart_buildings.run_floor_generator import build_config, draw_materials
    from smart_buildings.smart_control.utils.config_generator import generate_config
    from smart_buildings.smart_control.utils.scenario_generator import (
        load_scenario_from_parts, generate_scenario_from_config)

    row = TRAIN[case]
    building, weather = case.split("/")
    seed = row["seed"]
    public = p.STARTER / "smart_buildings"
    for name, expected in MANIFEST["weather_inputs"].items():
        check_text(public / name, expected)
    rng = random.Random(int.from_bytes(sha256(repr(list(p.SEEDS)).encode()).digest()[:8], "big"))
    material = list(draw_materials(rng, len(p.SEEDS)))[p.SEEDS.index(seed)]
    if row["geometry_profile"] == "default":
        raw = build_config(seed, building, "composite", material)
    else:
        raw = generate_config(name=building, seed=seed, building_shape="composite", **p.TRAIN_SCALE)
        raw["materials"] = material
    source = ROOT / "data/buildings" / (building + ".yaml")
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf8")
    check_text(source, row["building_sha256"])
    dest = ROOT / "data/scenarios"
    folder = dest / case
    gin = folder / "config.gin"
    if not gin.exists():
        config = load_scenario_from_parts(str(source), str(public / "weather" / (weather + ".yaml")),
                                          output_base_dir=str(dest))
        generate_scenario_from_config(config)
    p.verify_scenario(folder, public / "weather", weather, 2016)
    if p.scenario_hashes(folder) != row["hashes"]:
        raise ValueError(f"Kịch bản khác manifest T6 tại {case}")
    return gin


def dev_cases(source):
    source = Path(source).resolve()
    split = source / "configs/research_iteration_2/splits-v2.yaml"
    check_text(split, MANIFEST["split_sha256"])
    groups = p.read_yaml(split)["splits"]
    data = source / "experiments/research-iteration-2/scenario-preflight-v1"
    cases = {}
    for group in ("D2", "D3", "D4"):
        receipt = json.loads((data / f"scenario_receipt_{group.lower()}_pairs.json").read_text("utf8"))
        assert receipt["split_sha256"] == MANIFEST["split_sha256"] and receipt["group"] == group
        for case in groups[group]["pairs"]:
            if group != "D2" and case not in p.DEV_EXTRA:
                continue
            src = data / "scenarios" / case
            hashes = receipt["scenarios"][case]
            assert set(hashes) == {"config.gin", "floor_plan.npy", "zone_map.npy"}
            for name, digest in hashes.items():
                if p.file_sha(src / name) != digest:
                    raise ValueError(f"Sai biên nhận dev tại {case}/{name}")
            dest = ROOT / "dev" / case
            dest.mkdir(parents=True, exist_ok=True)
            gin = (src / "config.gin").read_text("utf8")
            for key, path in (("floor_plan_filepath", src / "floor_plan.npy"),
                              ("zone_map_filepath", src / "zone_map.npy"), ("metrics_path", dest / "metrics")):
                gin, n = re.subn(f"(?m)^{key} *=.*$", f'{key} = "{path.as_posix()}"', gin)
                assert n == 1
            cases[case] = dest / "config.gin"
            cases[case].write_text(gin, encoding="utf8")
    assert len(groups["D2"]["pairs"]) == 8 and len(cases) == 14 and set(p.DEV_EXTRA) <= cases.keys()
    return cases
