"""Niêm phong split v2 sau kiểm tra hình học, trước khi chấm điểm D2–D5."""

import argparse
import hashlib
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RESERVES = {"D2": range(700, 708), "D3": range(720, 732), "D4": range(740, 746), "D5": range(760, 770)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def update_splits(v1, buildings):
    lineage = {}
    used = set(v1["historical_or_rejected_seeds"])
    for name, split in v1["splits"].items():
        ids = list(split["building_seeds"])
        absent = [seed for seed in ids if seed not in buildings]
        available = [seed for seed in RESERVES[name] if seed in buildings]
        if len(available) < len(absent):
            raise ValueError(f"{name} thiếu seed dự phòng đạt kiểm tra hình học: {absent}")
        replacements = dict(zip(absent, available))
        lineage[name] = replacements
        for seed in absent:
            used.add(seed)
        for ix, seed in enumerate(ids):
            ids[ix] = replacements.get(seed, seed)
        if len(set(ids)) != len(ids) or used.intersection(ids):
            raise ValueError(f"{name} trùng seed lịch sử hoặc seed split khác.")
        used.update(ids)
        split["building_seeds"] = ids
        for key, entries in split.items():
            if key == "pairs" or key.endswith("_subset"):
                updated = []
                for pair in entries:
                    building, weather = pair.split("/")
                    seed = int(building.removeprefix("building_"))
                    updated.append(f"building_{replacements.get(seed, seed):04d}/{weather}")
                if len(set(updated)) != len(entries):
                    raise ValueError(f"{name}/{key} trùng cặp.")
                split[key] = updated
    return lineage


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--buildings", type=Path, required=True)
    args = parser.parse_args()
    directory = ROOT / "configs/research_iteration_2"
    old = directory / "splits-v1.yaml"
    if sha(old) != old.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("SHA-256 của split v1 không khớp.")
    sources = {int(p.stem.removeprefix("building_")): p for p in args.buildings.glob("building_*.yaml")}
    v2 = yaml.safe_load(old.read_text(encoding="utf-8"))
    lineage = update_splits(v2, sources)
    v2.update(
        split_id="iteration-2-building-and-weather-strip-v2",
        geometry_preflight="passed_before_d2_d5_scoring",
        geometry_replacements=lineage,
        parent_split_sha256=sha(old),
        building_yaml_sha256={
            f"building_{seed:04d}": sha(sources[seed])
            for split in v2["splits"].values() for seed in split["building_seeds"]
        },
    )
    output = directory / "splits-v2.yaml"
    content = yaml.safe_dump(v2, sort_keys=False, allow_unicode=True).encode("utf-8")
    checksum = hashlib.sha256(content).hexdigest()
    outputs = {output: content, output.with_suffix(".sha256"): f"{checksum}  {output.name}\n".encode("ascii")}
    for path, payload in outputs.items():
        if path.exists() and path.read_bytes() != payload:
            raise ValueError(f"Tệp khóa khác: {path}")
    for path, payload in outputs.items():
        if not path.exists():
            path.write_bytes(payload)
    print(f"Đã khóa split v2, SHA-256 {checksum}: {lineage}")


if __name__ == "__main__":
    main()
