"""Ghép đúng mã notebook T11 đã bàn giao vào gói đánh giá K2."""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools.report_t10_phase1 import ROOT, digest, encode, read_run


def build(folder):
    plan, reference, checkpoint = read_run(folder, "k2p2", 33)
    lock = json.loads((ROOT / "reports/tracks/t10_k2p1.json").read_bytes())["selected"]
    assert plan["code_sha256"] == lock["code_sha256"]
    assert plan["hybrids"]["H2"] == lock["params"]
    original = ROOT / "t10_k2p2_input.zip"
    assert digest(original.read_bytes()) == "6627eb76aee7307e8ab020b02435d88260644cde3df93be83adc5e108545d9dc"
    with ZipFile(original) as archive:
        old = archive.read("t10_k2p2_manifest.json")
        files = {name: archive.read(name) for name in plan["files"]}
    source = (ROOT / "kaggle_submission/t11_v23d_1p5k.ipynb").read_bytes()
    assert digest(source) == "44365cdde1dda463cd8a559ce7283c7dce626a592863735042b1acba4fe7e4ae"
    # Chỉ bỏ giao diện máy chủ khi gọi get_action trực tiếp trong bộ đo.
    module = "\n\n".join("".join(c["source"]) for c in json.loads(source)["cells"][2:-2])
    module = module.replace("from kaggle_evaluation import smart_buildings_inference_server", "")
    module = module.replace(", smart_buildings_inference_server.Policy", "")
    ns = {}
    exec(compile(module, "submission_t11", "exec"), ns)
    assert ns["REGIMES"] == lock["params"] and ns["SubmissionPolicy"].EXTRA_K == 1.5
    # Chỉ ghép phần đo cần thiết. Điểm của các đối chứng được đọc từ biên nhận.
    files = {k: v for k, v in files.items() if not k.startswith("research/t10_k2/")}
    for name in ("hybrids", "phase2", "phase2_t11"):
        path = f"research/t10_k2/{name}.py"
        files[path] = (ROOT / path).read_bytes()
    for folder in ("v24_regime_tuned", "v23d_h2", "v23d_t11", "t11_1p5k"):
        path = f"hvac/policies/{folder}/policy.py"
        files[path] = (ROOT / path).read_bytes()
    plan.pop("v23a", None)
    plan["hybrids"] = {"H2": lock["params"]}
    plan.update(reference=reference, previous_sha256=checkpoint, notebook_sha256=digest(source),
                locked_code_sha256=lock["code_sha256"], files={k: digest(v) for k,v in files.items()})
    plan["hashes"]["T11"] = digest(encode(dict(regimes=ns["REGIMES"], extra_k=1.5, min_people=5, history=6)))
    plan["code_sha256"] = digest(encode({k:v for k,v in plan["files"].items() if k.endswith((".py",".proto"))}))
    data = encode(plan)
    files["t10_k2p2t11_manifest.json"] = data
    output = ROOT / "experiments/t10_k2p2t11_input.zip"
    output.parent.mkdir(exist_ok=True)
    with ZipFile(output, "w") as archive:
        for name, payload in sorted(files.items()):
            archive.writestr(ZipInfo(name), payload, compress_type=ZIP_DEFLATED)
    book = json.loads((ROOT / "notebooks/t10_k2p2.ipynb").read_bytes())
    book["cells"][0]["source"] = ["# K2 pha 2 · So sánh H2 và v23d + T11 1,5 K trên 11 ca để dành"]
    for cell in book["cells"][1:]:
        text = "".join(cell["source"]).replace(digest(old), digest(data))
        text = text.replace(digest(original.read_bytes()), digest(output.read_bytes()))
        text = text.replace("k2p2", "k2p2t11").replace("research.t10_k2.phase2", "research.t10_k2.phase2_t11")
        compile(text, "Kaggle", "exec")
        cell["source"] = text.splitlines(True)
    (ROOT / "experiments/t10_k2p2t11.ipynb").write_bytes(encode(book))
    print("SHA-256 gói đánh giá", digest(output.read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)
