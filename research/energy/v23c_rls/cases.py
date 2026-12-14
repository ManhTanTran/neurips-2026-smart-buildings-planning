"""Khôi phục đúng tập T6 từ starter-kit và manifest đã khóa."""
from hashlib import sha256
import json
from pathlib import Path
import random
import re

import yaml
from research.energy.generate_t6 import (SEEDS, TRAIN_SCALE, scenario_hashes, verify_scenario,
                                         geometry_sha, file_sha)

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "reports/tracks/t6_synthetic_manifest.json"
assert file_sha(MANIFEST) == "826585a092ba65251d9dad412ba5a4b4c7b4ea8ce773d60e5b57a9cece487c2e"
META = json.loads(MANIFEST.read_text("utf-8"))
ROWS = {r["seed"]: r for r in META["synthetic"]}
SCREEN = (1010, 1011, 1012, 1015)
TRAIN = (1012, 1007, 1014, 1021, 1008, 1015, 1010, 1017, 1011, 1005)
DEV_EXTRA = ("building_0610/phoenix_7", "building_0611/phoenix_7", "building_0630/fairbanks_6",
             "building_0631/fairbanks_6", "building_0610/denver_1", "building_0630/singapore_2")


def check_text(data, expected):
    lf = data.replace(b"\r\n", b"\n")
    if expected not in {sha256(s).hexdigest() for s in (lf, lf.replace(b"\n", b"\r\n"))}:
        raise ValueError(f"Sai SHA văn bản, cần {expected}")


def preflight(starter):
    from smart_buildings import evaluate
    from smart_buildings.smart_control.simulator.simulator_flexible_floor_plan import SimulatorFlexibleGeometries
    import inspect
    assert Path(evaluate.__file__).resolve().parents[1] == starter
    for name, digest in META["weather_inputs"].items():
        check_text((starter / "smart_buildings" / name).read_bytes(), digest)
    code = inspect.getsource(SimulatorFlexibleGeometries.execute_step_sim)
    assert code.index("vav.update_settings(") < code.index("self.finite_differences_timestep(")
    print("Đã xác minh nguồn thời tiết và thứ tự lấy mẫu trước bước giải nhiệt.")


def generate(case, starter, data):
    from smart_buildings.run_floor_generator import build_config, draw_materials
    from smart_buildings.smart_control.utils.config_generator import generate_config
    from smart_buildings.smart_control.utils.scenario_generator import (
        generate_scenario_from_config, load_scenario_from_parts)
    seed = int(case.split("/")[0].split("_")[-1])
    row = ROWS[seed]
    assert case == row["case"]
    folder = data / "scenarios" / case
    building, strip = case.split("/")
    weather = starter / "smart_buildings/weather"
    if not (folder / "config.gin").exists():
        rng = random.Random(int.from_bytes(sha256(repr(list(SEEDS)).encode()).digest()[:8], "big"))
        material = draw_materials(rng, len(SEEDS))[SEEDS.index(seed)]
        raw = build_config(seed, building, "composite", material)
        if row["geometry_profile"] == "train_scale":
            raw = generate_config(name=building, seed=seed, building_shape="composite", **TRAIN_SCALE)
            raw["materials"] = material
        path = data / "buildings" / f"{building}.yaml"
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
        check_text(path.read_bytes(), row["building_sha256"])
        config = load_scenario_from_parts(str(path), str(weather / f"{strip}.yaml"),
                                          output_base_dir=str(data / "scenarios"))
        generate_scenario_from_config(config)
    verify_scenario(folder, weather, strip, 2016)
    assert geometry_sha(folder) == row["geometry_sha256"]
    assert scenario_hashes(folder) == row["hashes"], f"Sai tệp kịch bản {case}"
    return folder / "config.gin"


def dev_cases(dev):
    split = dev / "splits-v2.yaml"
    check_text(split.read_bytes(), META["split_sha256"])
    groups = yaml.safe_load(split.read_text("utf-8"))["splits"]
    cases = groups["D2"]["pairs"] + [c for c in DEV_EXTRA if any(
        c in groups[k]["pairs"] for k in ("D3", "D4"))]
    assert len(set(cases)) == len(cases) == 14
    return cases


def dev_config(case, dev, data):
    import shutil
    source = dev / "scenarios" / case
    target = data / "dev" / case
    target.mkdir(exist_ok=True, parents=True)
    for name in ("floor_plan.npy", "zone_map.npy", "config.yaml"):
        shutil.copyfile(source / name, target / name)
    gin = (source / "config.gin").read_text("utf-8")
    for key, name in (("floor_plan_filepath", "floor_plan.npy"), ("zone_map_filepath", "zone_map.npy"),
                      ("metrics_path", "metrics")):
        gin, n = re.subn(f"^{key} = .*", f'{key} = "{(target / name).as_posix()}"', gin, flags=re.M)
        assert n == 1
    path = target / "config.gin"
    path.write_text(gin.replace("\\", "/"), encoding="utf-8")
    return path
