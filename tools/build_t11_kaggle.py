"""Đóng gói phép đo T11 và ghim SHA-256 vào notebook Kaggle."""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import yaml

from hvac.registry import source_paths
from research.energy.t11 import CASES, ROOT

STARTER_COMMIT = "1fb75606d12e016463fbc63de704967c5b2bf9d5"
BOOK = ROOT / "notebooks/t11_lookahead.ipynb"
CORE = ("hvac/__init__.py", "research/energy/t11_policy.py",
        "hvac/policies/v0_baseline/LICENSE", "hvac/policies/v0_baseline/SOURCE.md",
        "research/energy/t11.py", "research/energy/t11_io.py",
        "research/energy/t11_session.py")


def synthetic_files(folder):
    manifest = json.loads(subprocess.check_output(
        ["git", "show", "track/t6-kaggle:reports/tracks/t6_synthetic_manifest.json"], cwd=ROOT))
    case = CASES[-1]
    record, = [r for r in manifest["synthetic"] if r["case"] == case]
    directory = folder/"scenarios"/case
    base = "smart_buildings/training_scenarios"
    files = {name: (directory/name).read_bytes() for name in ("floor_plan.npy", "zone_map.npy")}
    hashes = {k: sha256(v).hexdigest() for k, v in files.items()}
    config = yaml.safe_load((directory/"config.yaml").read_text(encoding="utf8"))
    del config["output_base_dir"]
    hashes["config.yaml"] = sha256(json.dumps(config, sort_keys=True, default=str).encode()).hexdigest()
    config["output_base_dir"] = base
    files["config.yaml"] = yaml.safe_dump(config).encode()
    gin = portable = (directory/"config.gin").read_text(encoding="utf8")
    for key, name in (("floor_plan_filepath", "floor_plan.npy"), ("zone_map_filepath", "zone_map.npy"),
                      ("metrics_path", "metrics")):
        old = f'{key} = "{(directory/name).as_posix()}"'
        gin = gin.replace(old, f"{key} = '{name}'")
        portable = portable.replace(old, f'{key} = "{base}/{case}/{name}"')
    hashes["config.gin"] = sha256(gin.encode()).hexdigest()
    grid = np.load(directory/"zone_map.npy", allow_pickle=False)
    geometry = sha256(repr(grid.shape).encode() + grid.astype("uint8").tobytes()).hexdigest()
    building = sha256((folder/"buildings/building_1015.yaml").read_bytes()).hexdigest()
    if (hashes != record["hashes"] or geometry != record["geometry_sha256"]
            or building != record["building_sha256"] or manifest["starter_commit"] != STARTER_COMMIT):
        raise ValueError("SHA-256 Minneapolis khác manifest T6.")
    files["config.gin"] = portable.encode()
    return {f"starter-kit/{base}/{case}/{k}": v for k, v in files.items()}, hashes


def starter_files(starter):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(starter), *args])

    names = git("ls-tree", "-r", "--name-only", STARTER_COMMIT, "smart_buildings").decode().splitlines()
    paths = {n for n in names if n.endswith((".py", ".proto")) and not n.endswith("_test.py")
             and "/eval_suite/" not in n and "/training_scenarios/" not in n}
    paths.update(("LICENSE", "NOTICE", "pyproject.toml"))
    paths.add("smart_buildings/weather/csv/minneapolis.csv")
    for case in CASES[:-1]:
        folder = "smart_buildings/training_scenarios/" + case
        config = git("show", f"{STARTER_COMMIT}:{folder}/config.gin").decode("utf8")
        weather, = re.findall(r"^weather_csv_path = ['\"](smart_buildings/weather/csv/[a-z]+\.csv)['\"]", config, re.M)
        paths.add(weather)
        paths.update(f"{folder}/{name}" for name in ("config.gin", "config.yaml", "floor_plan.npy", "zone_map.npy"))
    archive = git("archive", "--format=tar", STARTER_COMMIT, "--", *sorted(paths))
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        files = {entry.name: tree.extractfile(entry).read() for entry in tree if entry.isfile()}
    if files.keys() != paths:
        raise ValueError("Danh mục starter kit khác danh mục đã chọn.")
    return {"starter-kit/" + name: data for name, data in files.items()}


def build(starter, output, synthetic):
    entries = starter_files(starter)
    extra, hashes = synthetic_files(synthetic.resolve())
    entries.update(extra)
    # Ghim seed ngay khi GIN khởi tạo người, trước cả reset đầu tiên.
    binding = b"randomized_occupancy/RandomizedArrivalDepartureOccupancy:"
    for case in CASES:
        name = f"starter-kit/smart_buildings/training_scenarios/{case}/config.gin"
        if entries[name].count(binding) != 1:
            raise ValueError(f"Không xác định được cấu hình người của {case}.")
        entries[name] = entries[name].replace(binding, binding + b"\n  seed = 72001")
    paths = [*(ROOT / name for name in CORE), *source_paths("v6")]
    for path in paths:
        entries[path.relative_to(ROOT).as_posix()] = path.read_text(encoding="utf8").encode("utf8")
    for name, data in entries.items():
        if name.endswith((".gin", ".yaml", ".py")) and re.search(rb"[A-Za-z]:[/\\]Users[/\\]", data, re.I):
            raise ValueError(f"Còn đường dẫn cá nhân trong {name}.")
    manifest = json.dumps(dict(starter_commit=STARTER_COMMIT, cases=CASES, t6_hashes=hashes,
                               files={k: sha256(v).hexdigest() for k, v in entries.items()}),
                          sort_keys=True, indent=2).encode()
    entries["t11_bundle_manifest.json"] = manifest
    output.parent.mkdir(parents=True, exist_ok=True)
    pending = output.with_suffix(".tmp")
    with ZipFile(pending, "w") as archive:
        for name in sorted(entries):
            archive.writestr(ZipInfo(name), entries[name], compress_type=ZIP_DEFLATED)
    pending.replace(output)
    bundle_sha = sha256(output.read_bytes()).hexdigest()
    book = json.loads(BOOK.read_text(encoding="utf8"))
    code = book["cells"][1]["source"]
    for name, value in (("BUNDLE_SHA", bundle_sha), ("MANIFEST_SHA", sha256(manifest).hexdigest())):
        index, = [i for i, line in enumerate(code) if line.startswith(name + " = ")]
        code[index] = f'{name} = "{value}"\n'
    BOOK.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    print(f"Đã tạo {output.resolve()} ({len(entries)} tệp), SHA-256 {bundle_sha}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, default=ROOT / "starter-kit")
    parser.add_argument("--output", type=Path, default=ROOT / "experiments/energy/t11-kaggle/t11_input.zip")
    parser.add_argument("--synthetic", type=Path, default=ROOT.parents[1]/"t6"/ROOT.name/"experiments/synthetic/t6")
    args = parser.parse_args()
    build(args.starter, args.output, args.synthetic)
