"""Đóng gói phép đo T8 và ghim SHA-256 vào notebook Kaggle."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from hvac.registry import source_paths
from tools.track_bundle import STARTER_COMMIT, starter_files, write_session
from research.t8.t8 import CONFIRM, ROOT, SCREEN

BOOK = ROOT / "notebooks/t8_weekend_flush_kaggle.ipynb"
CORE = ("hvac/__init__.py", "hvac/registry.py", "hvac/versions.json",
        "hvac/policies/v0_baseline/LICENSE", "hvac/policies/v0_baseline/SOURCE.md",
        "research/energy/breakdown.py", "research/t8/t8.py", "research/checkpoints.py",
        "research/t8/t8_report.py", "research/t8/t8_session.py")


def build(starter, output):
    entries = starter_files(starter, (*SCREEN, *CONFIRM))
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
    write_session(BOOK, output, bundle_sha, manifest, "research.t8.t8_session")
    print(f"Đã tạo {output.resolve()} ({len(entries)} tệp), SHA-256 {bundle_sha}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, default=ROOT / "starter-kit")
    parser.add_argument("--output", type=Path, default=ROOT / "experiments/energy/t8-kaggle/t8_input.zip")
    args = parser.parse_args()
    build(args.starter, args.output)

