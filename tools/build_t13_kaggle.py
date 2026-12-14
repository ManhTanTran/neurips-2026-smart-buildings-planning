"""Đóng gói phép đo T13 và ghim SHA-256 vào notebook Kaggle."""

import argparse
import csv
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
from research.energy.t13 import CASES, PARITY, ROOT, STARTS

STARTER_COMMIT = "1fb75606d12e016463fbc63de704967c5b2bf9d5"
BOOK = ROOT / "notebooks/t13_k1.ipynb"
CORE = ("hvac/__init__.py", "hvac/registry.py", "hvac/versions.json",
        "hvac/policies/v0_baseline/LICENSE", "hvac/policies/v0_baseline/SOURCE.md",
        "research/energy/t13.py", "research/energy/t13_io.py",
        "research/energy/t13_session.py", "research/energy/t13_policy.py")


def starter_files(starter):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(starter), *args])

    names = git("ls-tree", "-r", "--name-only", STARTER_COMMIT, "smart_buildings").decode().splitlines()
    paths = {n for n in names if n.endswith((".py", ".proto")) and not n.endswith("_test.py")
             and "/eval_suite/" not in n and "/training_scenarios/" not in n}
    paths.update(("LICENSE", "NOTICE", "pyproject.toml"))
    for case in (*CASES, PARITY):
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


V23_SHA = "e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e"
T9_SHA = "34eaebad9679a92c48a7230e04e2f64f7b2823aea1fb69658c0d62f6f59140ff"
MAIN = Path("D:/Work/Machine learning") / ROOT.name
T9 = ROOT.parents[1]/"t9"/ROOT.name/"experiments/energy/t9-kaggle/api-a6e136da/output-v2/t9_nights.csv"


def controller():
    raw = (MAIN/"kaggle_submission/v23c_t6_g01_02.ipynb").read_bytes()
    if sha256(raw).hexdigest() != V23_SHA:
        raise ValueError("Sai SHA-256 notebook v23c.")
    cells = ["".join(c["source"]) for c in json.loads(raw)["cells"]]
    base = json.loads((MAIN/"kaggle_submission/v6_rule.ipynb").read_bytes())
    if cells[2:8] != ["".join(c["source"]) for c in base["cells"][2:8]]:
        raise ValueError("Các ô nền khác v6.")
    code = "\n\n".join(cells[2:9]).replace(
        "from kaggle_evaluation import smart_buildings_inference_server", "").replace(
        ", smart_buildings_inference_server.Policy", "")
    compile(code, "controller.py", "exec")
    return code.encode()


def reference():
    raw = T9.read_bytes()
    if sha256(raw).hexdigest() != T9_SHA:
        raise ValueError("Sai SHA-256 CSV T9.")
    scores = {}
    for row in csv.DictReader(raw.decode("utf-8-sig").splitlines()):
        if row["level"] in ("0", "3"):
            pair = scores.setdefault(row["case"], {}).setdefault(row["start_step"], {})
            pair[str(int(row["level"])//3)] = float(row["score_288"])
    skipped = sorted(set(scores)-set(CASES))
    if len(scores) != 12 or len(skipped) != 4 or any(
        set(nights) != set(map(str, STARTS)) or any(set(p) != {"0","1"} for p in nights.values())
        for nights in scores.values()):
        raise ValueError("Thiếu đêm T9.")
    if any(p["0"] != p["1"] for c in skipped for p in scores[c].values()):
        raise ValueError("M3 có thay đổi ở ca bỏ qua.")
    return json.dumps(dict(scores=scores, zero_delta_cases=skipped, source_sha256=T9_SHA,
                           denominator_288=sum(p["0"] for n in scores.values() for p in n.values())),
                      sort_keys=True).encode()


def build(starter, output):
    entries = starter_files(starter)
    entries["controller.py"] = controller()
    entries["t13_reference.json"] = reference()
    paths = [*(ROOT / name for name in CORE), *source_paths("v6"),
             *(ROOT / "hvac/policies/v22_night_planner").glob("*.py")]
    for path in paths:
        entries[path.relative_to(ROOT).as_posix()] = path.read_text(encoding="utf8").encode("utf8")
    manifest = json.dumps(dict(v23c_sha=V23_SHA, starter_commit=STARTER_COMMIT, cases=CASES, parity_only=PARITY,
                               files={k: sha256(v).hexdigest() for k, v in entries.items()}),
                          sort_keys=True, indent=2).encode()
    entries["t13_bundle_manifest.json"] = manifest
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
    parser.add_argument("--starter", type=Path, default=MAIN / "starter-kit")
    parser.add_argument("--output", type=Path, default=ROOT / "experiments/energy/t13-kaggle/t13_k1_input.zip")
    args = parser.parse_args()
    build(args.starter, args.output)
