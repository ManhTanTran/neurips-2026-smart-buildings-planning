"""Đóng gói phép đo T8 và ghim SHA-256 vào notebook Kaggle."""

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

from hvac.registry import source_paths
from research.energy.t8 import CONFIRM, ROOT, SCREEN

STARTER_COMMIT = "1fb75606d12e016463fbc63de704967c5b2bf9d5"
BOOK = ROOT / "notebooks/t8_weekend_flush_kaggle.ipynb"
CORE = ("hvac/__init__.py", "hvac/registry.py", "hvac/versions.json",
        "hvac/policies/v0_baseline/LICENSE", "hvac/policies/v0_baseline/SOURCE.md",
        "research/energy/breakdown.py", "research/energy/t8.py", "research/energy/t8_io.py",
        "research/energy/t8_report.py", "research/energy/t8_session.py")


def starter_files(starter):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(starter), *args])

    names = git("ls-tree", "-r", "--name-only", STARTER_COMMIT, "smart_buildings").decode().splitlines()
    paths = {n for n in names if n.endswith((".py", ".proto")) and not n.endswith("_test.py")
             and "/eval_suite/" not in n and "/training_scenarios/" not in n}
    paths.update(("LICENSE", "NOTICE", "pyproject.toml"))
    for case in (*SCREEN, *CONFIRM):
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


def build(starter, output):
    entries = starter_files(starter)
    paths = [*(ROOT / name for name in CORE), *source_paths("v6"),
             *(ROOT / "hvac/policies/v21_weekend_flush").glob("*.py")]
    for path in paths:
        entries[path.relative_to(ROOT).as_posix()] = path.read_text(encoding="utf8").encode("utf8")
    manifest = json.dumps(dict(starter_commit=STARTER_COMMIT, screen=SCREEN, confirm=CONFIRM,
                               files={k: sha256(v).hexdigest() for k, v in entries.items()}),
                          sort_keys=True, indent=2).encode()
    entries["t8_bundle_manifest.json"] = manifest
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
    parser.add_argument("--output", type=Path, default=ROOT / "experiments/energy/t8-kaggle/t8_input.zip")
    args = parser.parse_args()
    build(args.starter, args.output)

