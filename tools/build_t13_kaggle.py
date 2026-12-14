"""Đóng gói phép đo T13 và ghim SHA-256 vào notebook Kaggle."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from hvac.registry import source_paths
from tools.track_bundle import STARTER_COMMIT, starter_files, write_session
from research.t13.t13 import CASES, PARITY, ROOT, STARTS

BOOK = ROOT / "notebooks/t13_k1.ipynb"
CORE = ("hvac/__init__.py", "hvac/registry.py", "hvac/versions.json",
        "hvac/policies/v0_baseline/LICENSE", "hvac/policies/v0_baseline/SOURCE.md",
        "research/t13/t13.py", "research/checkpoints.py",
        "research/t13/t13_session.py", "research/t13/t13_policy.py")


V23_SHA = "e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e"
T9_SHA = "34eaebad9679a92c48a7230e04e2f64f7b2823aea1fb69658c0d62f6f59140ff"
MAIN = ROOT
T9 = ROOT / "experiments/energy/t9-kaggle/api-a6e136da/output-v2/t9_nights.csv"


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
    entries = starter_files(starter, (*CASES, PARITY))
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
    write_session(BOOK, output, bundle_sha, manifest, "research.t13.t13_session")
    print(f"Đã tạo {output.resolve()} ({len(entries)} tệp), SHA-256 {bundle_sha}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, default=MAIN / "starter-kit")
    parser.add_argument("--output", type=Path, default=ROOT / "experiments/energy/t13-kaggle/t13_k1_input.zip")
    args = parser.parse_args()
    build(args.starter, args.output)
