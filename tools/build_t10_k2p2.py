"""Tạo phiên K2 pha 2 từ mã H2 và bản v23a đã kiểm tra ở pha 1."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from tools.build_t10_kaggle import HOLD, ROOT, checked, from_t6, scenario
from tools.build_t10_k2p1 import digest, encode


def build(synthetic):
    locked = json.loads((ROOT / "reports/tracks/t10_k2p1.json").read_bytes())["selected"]
    original = ROOT / "t10_k2p1h_input.zip"
    with ZipFile(original) as archive:
        raw = archive.read("t10_k2p1h_manifest.json")
        old = json.loads(raw)
        files = {n: checked(archive.read(n), sha, n) for n, sha in old["files"].items()
                 if not n.startswith("scenarios/")}
    codes = {name: digest(data) for name, data in files.items() if name.endswith((".py", ".proto"))}
    assert digest(encode(codes)) == locked["code_sha256"] == old["code_sha256"]
    assert locked["label"] == "H2" and locked["params"] == old["hybrids"]["H2"]
    assert digest(encode(locked["params"])) == locked["params_sha256"] == old["hashes"]["H2"]
    assert codes["research/t10_k2/v23a.py"] == "ae0b730bb242c52b3cc65f4a02569baecf2ff548ca46029fb06df3b7d06febd6"
    manifest = json.loads(from_t6("reports/tracks/t6_synthetic_manifest.json"))
    records = {r["seed"]: r for r in manifest["synthetic"]}
    groups = {g: [records[i]["case"] for i in ids] for g, ids in HOLD.items()}
    rooms = {}
    for ids in HOLD.values():
        for i in ids:
            r = records[i]
            rooms[r["case"]] = r["rooms"]
            files.update(scenario(synthetic, r))
            name = f"weather/csv/{r['climate']}.csv"
            checked(files["starter-kit/smart_buildings/" + name], manifest["weather_inputs"][name], name)
    assert len(rooms) == 11 and not rooms.keys() & old["rooms"].keys()
    runner = "research/t10_k2/phase2.py"
    files[runner] = (ROOT / runner).read_bytes()
    hashes = dict(v6=digest(encode({})),
                  v23a=old["hashes"]["v23a"], H2=locked["params_sha256"])
    plan = dict(rooms=rooms, groups=groups, hashes=hashes, hybrids=old["hybrids"],
                v23a=dict(mild=old["variants"]["v23a"]["warm"], cold=old["variants"]["v23a"]["cold"]),
                code_sha256=locked["code_sha256"], files={k: digest(v) for k,v in files.items()})
    data = encode(plan)
    files["t10_k2p2_manifest.json"] = data
    output = ROOT / "t10_k2p2_input.zip"
    with ZipFile(output, "w") as archive:
        for name, content in sorted(files.items()):
            archive.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
    book = json.loads((ROOT / "notebooks/t10_k2p1h.ipynb").read_bytes())
    book["cells"][0]["source"] = ["# K2 pha 2 · v6, v23a và H2 trên 11 ca để dành"]
    for cell in book["cells"][1:]:
        text = "".join(cell["source"]).replace(digest(raw), digest(data))
        text = text.replace(digest(original.read_bytes()), digest(output.read_bytes()))
        text = text.replace("k2p1h", "k2p2").replace("research.t10_k2.hybrids", "research.t10_k2.phase2")
        compile(text, "Kaggle", "exec")
        cell["source"] = text.splitlines(True)
    (ROOT / "notebooks/t10_k2p2.ipynb").write_bytes(encode(book))
    print(groups, digest(output.read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("synthetic", type=Path)
    build(parser.parse_args().synthetic.resolve())
