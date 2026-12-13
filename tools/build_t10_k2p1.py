"""Khóa K1 và tạo gói so sánh ba policy từ đúng input của phiên hai."""
import argparse
import ast
import json
from pathlib import Path
import runpy
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from research.t10.search import BOUNDS, evaluate
from research.t10.storage import digest
from tools.t10_v23a import SOURCE_SHA, verified_source

ROOT = Path(__file__).resolve().parents[1]


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode()


def lock_group(folder, group, fingerprint, cases):
    prefix = folder / group / f"t10_{group}"
    result = json.loads(prefix.with_name(prefix.name + "_result.json").read_bytes())
    path = prefix.with_name(prefix.name + "_checkpoint.zip")
    if result["status"] != "complete" or digest(path.read_bytes()) != result["checkpoint_sha256"]:
        raise ValueError(f"K1 chưa hoàn tất hoặc checkpoint sai SHA-256 ở {group}")
    rows = {}
    with ZipFile(path) as archive:
        header = json.loads(archive.read(f"t10_{group}_receipts.json"))
        if header["identity"] != [group, fingerprint]:
            raise ValueError("Sai nhóm hoặc gói K1")
        for name, expected in header["files"].items():
            data = archive.read(name)
            r = json.loads(data)
            if (digest(data) != expected or r["input_sha256"] != fingerprint or r["group"] != group
                    or r["steps"] != 2016 or r["seed"] != 73001 or r["case"] not in cases):
                raise ValueError(f"Biên nhận lỗi {name}")
            rows.setdefault(r["label"], {})[r["case"]] = r
    base = [rows["v6"][c] for c in cases]
    scores = {}
    for label, records in rows.items():
        ordered = [records[c] for c in cases]
        params = ordered[0]["params"]
        if any(r["params"] != params for r in ordered) or set(params) != set(BOUNDS[group]):
            raise ValueError(f"Sai tham số {label}")
        scores[label] = dict(label=label, params=params, **evaluate(ordered, base))
    best = min((r for r in scores.values() if r["qualified"]), key=lambda r: r["score"])
    if best["params"] != result["best"]["params"] or best["score"] > .997 * scores["v6"]["score"]:
        raise ValueError("Cần xét lại bộ thắng K1 trước khi khóa")
    anchor = min((scores[k] for k in ("MILD", "COLD", "g01-02")), key=lambda r: r["score"])
    return rows["v6"], dict(best=best, anchor=anchor, baseline=scores["v6"]["score"], cases=cases,
                            count=len(scores), checkpoint_sha256=result["checkpoint_sha256"])


def build(folder, notebook):
    original = ROOT / "t10_input.zip"
    book = json.loads((ROOT / "notebooks/t10_warm.ipynb").read_bytes())
    setup = "".join(book["cells"][1]["source"])
    with ZipFile(original) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    old = files.pop("t10_manifest.json")
    fingerprint = digest(old)
    if fingerprint not in setup or digest(original.read_bytes()) not in setup:
        raise ValueError("Sai input K1")
    m = json.loads(old)
    baseline, summary, tuned = {}, {}, {}
    for group, cases in m["groups"].items():
        ref, data = lock_group(folder, group, fingerprint, cases)
        baseline.update(ref)
        summary[group] = data
        tuned[group] = data["best"]["params"]
    helpers = runpy.run_path(str(ROOT / "tests/t10/test_k1.py"))
    module = verified_source(notebook, helpers["meta"], helpers["observe"])
    regimes = ast.literal_eval(next(n.value for n in ast.parse(module).body if isinstance(n, ast.Assign)
                                    and getattr(n.targets[0], "id", "") == "REGIMES"))
    full = {"warm": regimes["mild"], "cold": regimes["cold"]}
    variants = {"v23a": full, "T10": tuned, "T10+A": {g: full[g] | tuned[g] for g in tuned}}
    files["research/t10_k2/v23a.py"] = module.encode()
    files["research/t10_k2/phase1.py"] = (ROOT / "research/t10_k2/phase1.py").read_bytes()
    hashes = {k: digest(v) for k, v in files.items()}
    code = digest(encode({k: v for k, v in hashes.items() if k.endswith((".py", ".proto"))}))
    lock = dict(groups=summary, code_sha256=code, v23a_notebook_sha256=SOURCE_SHA, variants=variants,
                hashes={k: digest(encode(v)) for k, v in variants.items()})
    (ROOT / "reports/tracks/t10_k1_lock.json").write_bytes(encode(lock))
    manifest = encode(dict(**lock, rooms=m["rooms"], baseline=baseline, files=hashes))
    files["t10_k2p1_manifest.json"] = manifest
    output = ROOT / "t10_k2p1_input.zip"
    with ZipFile(output, "w") as archive:
        for name, data in sorted(files.items()):
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    setup = setup.replace(fingerprint, digest(manifest)).replace(digest(original.read_bytes()), digest(output.read_bytes()))
    setup = setup.replace('GROUP = "warm"', 'GROUP = "k2p1"').replace("t10_input", "t10_k2p1_input")
    setup = setup.replace("t10_manifest.json", "t10_k2p1_manifest.json")
    book["cells"][0]["source"] = ["# T10 · K2 pha 1 trên 12 ca K1\n",
        "Gắn Dataset riêng tư t10_k2p1_input.zip, chọn CPU, bật Internet rồi Save & Run All. ",
        "Tải t10_k2p1_result.json và t10_k2p1_checkpoint.zip. Nếu phiên tạm dừng, gắn thêm checkpoint để tiếp tục.\n",
        "HBD của nmindui (Apache-2.0). Bộ thời tiết v23a theo une-vie-à-viber."]
    book["cells"][1]["source"] = setup.splitlines(True)
    last = "".join(book["cells"][-1]["source"]).replace("research.t10.runner", "research.t10_k2.phase1")
    book["cells"][-1]["source"] = last.splitlines(True)
    for cell in book["cells"][1:]:
        compile("".join(cell["source"]), "<ô Kaggle>", "exec")
    (ROOT / "notebooks/t10_k2p1.ipynb").write_bytes(encode(book))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("notebook", type=Path)
    args = parser.parse_args()
    build(args.folder, args.notebook)
