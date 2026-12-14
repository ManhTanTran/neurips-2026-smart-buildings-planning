"""Đóng gói mã và đúng tập huấn luyện T6 cho notebook Kaggle."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from hvac.registry import source_paths, source_sha
from research.energy import generate_t6 as data, tune_v16 as tune


ROOT = Path(__file__).resolve().parents[1]
CORE = (
    "hvac/__init__.py", "hvac/registry.py", "hvac/versions.json",
    "research/energy/breakdown.py", "research/energy/generate_t6.py",
    "research/energy/run_t6_train.py", "research/energy/tune_v16.py",
    "reports/tracks/t6_synthetic_manifest.json",
)


def git(starter, *args):
    return subprocess.check_output(["git", "-C", str(starter), *args])


def starter_files(starter, manifest):
    commit = manifest["starter_commit"]
    if git(starter, "rev-parse", "HEAD").decode().strip() != commit:
        raise ValueError("Starter kit khác commit đã khóa.")
    listing = git(starter, "ls-tree", "-r", "--name-only", commit, "smart_buildings").decode().splitlines()
    names = ["LICENSE", "NOTICE", "pyproject.toml"]
    names += [name for name in listing if name.endswith((".py", ".proto"))
              and "/eval_suite/" not in name and not name.endswith("_test.py")]
    archive = git(starter, "archive", commit, "--", *names)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        for entry in tree:
            if entry.isfile():
                yield f"starter-kit/{entry.name}", tree.extractfile(entry).read()
    for name, expected in manifest["weather_inputs"].items():
        payload = (starter / "smart_buildings" / name).read_bytes()
        if sha256(payload).hexdigest() != expected:
            raise ValueError(f"Thời tiết đã đổi: {name}.")
        yield f"starter-kit/smart_buildings/{name}", payload
    yield "starter-kit/.t6-starter-commit", (commit + "\n").encode("ascii")


def scenario_files(synthetic, manifest):
    for record in tune.training_set(manifest):
        case = record["case"]
        folder = synthetic / "scenarios" / case
        building = synthetic / "buildings" / (case.split("/")[0] + ".yaml")
        if (data.scenario_hashes(folder) != record["hashes"]
                or data.file_sha(building) != record["building_sha256"]):
            raise ValueError(f"Dữ liệu kịch bản đã đổi: {case}.")
        yield f"experiments/synthetic/t6/buildings/{building.name}", building.read_bytes()
        for name in data.ARTIFACTS:
            file = folder / name
            payload = file.read_bytes()
            if name == "config.gin":
                gin = file.read_text(encoding="utf-8")
                for binding, target in (("floor_plan_filepath", "floor_plan.npy"),
                                        ("zone_map_filepath", "zone_map.npy"), ("metrics_path", "metrics")):
                    exact = f'{binding} = "{(folder / target).as_posix()}"'
                    if exact not in gin.splitlines():
                        raise ValueError(f"Thiếu đường dẫn {binding} trong {case}.")
                    gin = gin.replace(exact, f'{binding} = "@T6_SCENARIO@/{target}"')
                payload = gin.encode("utf-8")
            elif name == "config.yaml":
                yaml_text = file.read_text(encoding="utf-8")
                yaml_text, count = re.subn(r"^output_base_dir:.*$", "output_base_dir: '@T6_SCENARIO@'", yaml_text, flags=re.M)
                if count != 1:
                    raise ValueError(f"Thiếu đường dẫn output trong {case}.")
                payload = yaml_text.encode("utf-8")
            yield f"experiments/synthetic/t6/scenarios/{case}/{name}", payload


def vendor_files(vendor):
    for name in ("cma", "cma-4.6.0.dist-info"):
        directory = vendor / name
        if not directory.is_dir():
            raise FileNotFoundError(directory)
        for path in sorted(directory.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                yield "vendor/" + path.relative_to(vendor).as_posix(), path.read_bytes()


def build(starter, synthetic, vendor, output):
    manifest = tune.read_json(data.MANIFEST)
    entries = dict(starter_files(starter, manifest))
    entries.update(scenario_files(synthetic, manifest))
    entries.update(vendor_files(vendor))
    paths = [ROOT / name for name in CORE] + list(source_paths("v20"))
    entries.update({path.relative_to(ROOT).as_posix(): path.read_bytes() for path in paths})
    hashes = {name: sha256(payload).hexdigest() for name, payload in entries.items()}
    entries["t6_bundle_manifest.json"] = (json.dumps(
        dict(base="hvac:v20", base_sha256=source_sha("v20"),
             starter_commit=manifest["starter_commit"], files=hashes),
        ensure_ascii=False, sort_keys=True, indent=2,
    ) + "\n").encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    pending = output.with_suffix(".tmp")
    with ZipFile(pending, "w") as archive:
        for name, payload in sorted(entries.items()):
            archive.writestr(ZipInfo(name), payload, compress_type=ZIP_DEFLATED)
    pending.replace(output)
    print(f"Đã tạo {output}, {len(entries)} tệp, SHA-256 {data.file_sha(output)}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--synthetic", type=Path, required=True)
    parser.add_argument("--cma-vendor", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.starter.resolve(), args.synthetic.resolve(), args.cma_vendor.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
