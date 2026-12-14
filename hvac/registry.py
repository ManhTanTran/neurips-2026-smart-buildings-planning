"""Ánh xạ mã phiên bản, lớp điều khiển và lịch sử phát triển."""

from hashlib import file_digest, sha256
from importlib import import_module
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERSIONS_PATH = ROOT / "hvac/versions.json"


def read_history():
    return json.loads(VERSIONS_PATH.read_text(encoding="utf-8"))


def version(version_id):
    for row in read_history()["versions"]:
        if version_id in (row["id"], row["folder"], *row.get("aliases", [])):
            return row
    raise ValueError(f"Không có phiên bản HVAC {version_id!r}.")


def policy_type(version_id):
    row = version(version_id)
    module = import_module(f"hvac.policies.{row['folder']}.{row.get('module', 'policy')}")
    version_id = row["id"]
    entry = {"v0": "HeatBalanceDispatchPolicy", "v1": "ModularHbdPolicy"}.get(version_id, f"{version_id.upper()}Policy")
    return getattr(module, row.get("entry", entry))


def source_paths(version_id):
    rows = {row["id"]: row for row in read_history()["versions"]}
    version_id = version(version_id)["id"]
    lineage = []
    while version_id is not None:
        if version_id in lineage:
            raise ValueError("Chuỗi phiên bản HVAC có vòng lặp.")
        lineage.append(version_id)
        version_id = rows[version_id]["parent"]
    common = ROOT / "hvac/common"
    yield from sorted(common.rglob("*.py"))
    for ancestor in reversed(lineage):
        folder = ROOT / "hvac/policies" / rows[ancestor]["folder"]
        for dependency in rows[ancestor].get("extra_sources", []):
            yield ROOT / dependency
        yield from sorted(folder.rglob("*.py"))


def source_sha(version_id):
    entries = []
    for path in source_paths(version_id):
        with path.open("rb") as stream:
            entries.append((path.relative_to(ROOT).as_posix(), file_digest(stream, "sha256").hexdigest()))
    return sha256(json.dumps(entries).encode("utf-8")).hexdigest()
