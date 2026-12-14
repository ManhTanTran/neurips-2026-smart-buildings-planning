"""Khóa H1/H2 trước khi đọc điểm. Kiểm tra lại các lượt T6 có thể dùng chung."""
import argparse
import ast
import json
from datetime import datetime, timezone
from pathlib import Path
import runpy
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import numpy as np

from hvac.policies.v6_preflush.policy import V6Policy
from research.t10.storage import digest
from research.t10_k2.hybrids import policies
from tools.build_t10_kaggle import weather
from tools.build_t10_k2p1 import ROOT, encode


def checksum(data):
    return digest(json.dumps(data, sort_keys=True, allow_nan=False).encode())


def cache(folder, plan, spec):
    source = folder.parents[3]
    manifest = json.loads((folder / "manifest.json").read_bytes())
    assert checksum(manifest) == folder.name
    for filename, key in (("research/energy/tune_v16.py", "runner_sha256"),
                          ("research/energy/breakdown.py", "breakdown_sha256"),
                          ("reports/tracks/t6_synthetic_manifest.json", "synthetic_sha256")):
        assert digest((source / filename).read_bytes()) == manifest[key]
    assert manifest["base_source_sha256"] == "cd21a3e0093cdcd0a3b673d4f4742417bbff7ad046c98c79178a8e0b851c0b5b"
    for name, expected in plan["files"].items():
        if name.startswith("hvac/") and name.endswith(".py") and "v24_" not in name:
            assert digest((source / name).read_bytes()) == expected
    reuse = {}
    for case, ref in plan["baseline"].items():
        key = case.replace("/", "__") + "-73001"
        for label in ("base", "g01-02"):
            path = folder / "train" / label / (key + ".json")
            if not path.exists():
                break
            candidate = dict(base="hvac:v20", params={} if label == "base" else spec)
            row = json.loads(path.read_bytes())
            if (row["fingerprint"] != checksum([folder.name, candidate, key])
                    or any(row[k] != ref[k] for k in ("case", "seed", "steps", "initial_sha", "occupancy_sha"))
                    or abs(row["score"] - sum(row["parts"].values())) > 1e-8):
                break
            if label == "base" and row["action_sha"] != ref["action_sha"]:
                break
        else:
            reuse[case] = dict(row, **row["parts"], receipt_sha256=digest(path.read_bytes()))
    return reuse


def verify_warm(plan, files, starter, source):
    fixtures = runpy.run_path(str(ROOT / "tests/t10/test_k1.py"))
    namespace = {}
    exec(files["research/t10_k2/v23a.py"], namespace)
    cls = policies(plan["hybrids"], namespace["SubmissionPolicy"])["warm"]
    data = json.loads((source / "reports/tracks/t6_synthetic_manifest.json").read_bytes())
    records = {r["case"]: r for r in data["synthetic"]}
    for case in plan["groups"]["warm"]["cases"]:
        r = records[case]
        name = f"weather/csv/{r['climate']}.csv"
        times, temperatures = weather(starter / "smart_buildings" / name, data["weather_inputs"][name])
        start = datetime.fromisoformat(r["start"]).replace(tzinfo=timezone.utc).timestamp()
        policy = cls(fixtures["meta"]())
        for i, temp in enumerate(np.interp(start + 300 * np.arange(2016), times, temperatures)):
            obs = fixtures["observe"](i)
            obs[1] = temp
            policy.get_action(obs)
        print(f"{case} khớp 2.016 lệnh giả.", flush=True)


def build(folder, notebook):
    original = ROOT / "t10_k2p1_input.zip"
    with ZipFile(original) as z:
        files = {n: z.read(n) for n in z.namelist()}
    old = files.pop("t10_k2p1_manifest.json")
    plan = json.loads(old)
    assert all(digest(files[n]) == h for n, h in plan["files"].items())
    tree = ast.parse("".join(json.loads(notebook.read_bytes())["cells"][8]["source"]))
    spec = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body[-1].body if isinstance(n, ast.Assign)}
    assert len(spec) == 8
    base = {key: getattr(V6Policy, key) for key in plan["variants"]["v23a"]["warm"]}
    warm = base | spec
    plan["hybrids"] = {"v23c": warm, "H1": dict(warm=warm, cold=plan["variants"]["v23a"]["cold"]),
                       "H2": dict(warm=warm, cold=base | plan["variants"]["T10"]["cold"])}
    plan["hashes"].update({k: digest(encode(v)) for k, v in plan["hybrids"].items()})
    plan["reuse"] = cache(folder, plan, spec)
    print("Dùng lại T6", sorted(plan["reuse"]))
    verify_warm(plan, files, notebook.parents[1] / "starter-kit", folder.parents[3])
    files["research/t10_k2/hybrids.py"] = (ROOT / "research/t10_k2/hybrids.py").read_bytes()
    plan["files"] = {n: digest(v) for n, v in files.items()}
    plan["code_sha256"] = digest(encode({n: h for n, h in plan["files"].items() if n.endswith((".py", ".proto"))}))
    manifest = encode(plan)
    files["t10_k2p1h_manifest.json"] = manifest
    output = ROOT / "t10_k2p1h_input.zip"
    with ZipFile(output, "w") as archive:
        for name, data in sorted(files.items()):
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    book = json.loads((ROOT / "notebooks/t10_k2p1.ipynb").read_bytes())
    book["cells"][0]["source"] = ["# K2 pha 1 bổ sung · v23c, H1 và H2 trên 12 ca K1"]
    for cell in book["cells"][1:]:
        text = "".join(cell["source"]).replace(digest(old), digest(manifest))
        text = text.replace(digest(original.read_bytes()), digest(output.read_bytes()))
        text = text.replace("k2p1", "k2p1h").replace("research.t10_k2.phase1", "research.t10_k2.hybrids")
        compile(text, "Kaggle", "exec")
        cell["source"] = text.splitlines(True)
    (ROOT / "notebooks/t10_k2p1h.ipynb").write_bytes(encode(book))
    print(digest(output.read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("notebook", type=Path)
    args = parser.parse_args()
    build(args.folder, args.notebook)
