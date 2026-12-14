"""Đóng gói ngoại tuyến, không import bộ mô phỏng."""
import base64
import csv
from hashlib import sha256
from io import BytesIO
import json
import lzma
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import numpy as np
import nbformat as nb

from diagnose import MINN, PARTS, check, tag, jobs, GROUPS

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
OLD = MAIN / "experiments" / "T11-occupancy-recovery/v6"
T6 = MAIN / "experiments/synthetic/t6/scenarios"
TARGET = HERE / "t12_buoc1_cpu.ipynb"
SCENES = "starter-kit/smart_buildings/training_scenarios/"


def verify(data, digest):
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Sai SHA-256, cần {digest}")
    return data


def sources(data):
    return ["".join(c["source"]) for c in json.loads(data)["cells"]]


def main():
    src = (MAIN / "kaggle_submission/v23c_t6_g01_02.ipynb").read_bytes()
    cells = sources(verify(src, "e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e"))
    assert cells[2:8] == sources((MAIN / "kaggle_submission/v6_rule.ipynb").read_bytes())[2:8]
    old = sources(verify((OLD / "t11_recovery_v6.ipynb").read_bytes(),
                         "332200027b334afc4828c12ed3cfa5958f678675a32b4dad418bef52ce70afff"))
    blob = base64.b64decode(old[2].split('"""')[1])
    verify(blob, "aa12bebe54d1ea7fc6bc6bbb2df359d528514862c0c3cd12f5564b4c2867d6cc")
    archive = ZipFile(BytesIO(lzma.decompress(blob)))
    digest = "c45d3e128a50d2b0fb9f3f8b1abbf40c37940aa469b73a33b18a370a65a192be"
    m = json.loads(verify(archive.read("t11_occupancy_manifest.json"), digest))
    files = {k: verify(archive.read(k), v) for k, v in m["files"].items()
             if k.startswith("starter-kit/") or (k.startswith("hvac/") and "t11_occupancy" not in k)}
    cp = (OLD / "t11_occupancy_checkpoint.zip").read_bytes()
    verify(cp, "298e90639fa86b8119a692957867ce0bc2e265ac005076e2517149261fe2a9cf")
    z = ZipFile(BytesIO(cp))
    index = json.loads(z.read("t11_occupancy_checkpoint.json"))
    res = json.loads((OLD / "t11_occupancy_result.json").read_bytes())
    assert digest == index["manifest_sha"] == res["manifest_sha"]
    assert res["label"] == "v6" and res["complete"] and res["cases"] == m["cases"]
    rows = list(csv.DictReader((OLD / "t11_occupancy_cases.csv").read_text("utf-8-sig").splitlines()))
    assert len(rows) == len(index["files"]) == len(set(m["cases"])) == 8
    scores = []
    for case in m["cases"]:
        row, = [r for r in rows if r["case"] == case]
        name = case.replace("/", "__") + "_A.npz"
        data = verify(z.read(name), index["files"][name])
        with np.load(BytesIO(data)) as f:
            assert str(f["case"]) == case and str(f["arm"]) == "A"
            assert int(f["seed"]) == 74112 and int(f["steps"]) == 2880
            assert all(str(f[k]) == row[k] for k in ("people_sha", "initial_sha"))
            check(f, 2880)
            for k in PARTS:
                np.testing.assert_allclose(f[k].mean(), float(row[k]), rtol=1e-12, atol=1e-15)
            scores.append(f["score"].mean())
    np.testing.assert_allclose(np.mean(scores), res["score"], rtol=1e-12)
    print("Đã xác minh 8/8 ca v6, điểm trung bình", np.mean(scores))
    weather = "starter-kit/smart_buildings/weather/csv/minneapolis.csv"
    files[weather] = verify((MAIN / weather).read_bytes(),
                            "d9bcee725631054802e075dca472833f65980fa511814c00cf1c7d87412834e0")
    folder = T6 / MINN
    gin = verify((folder / "config.gin").read_bytes(),
                 "3fa3394eb11390e22b7b9eb4de741dafb8eec5ab6bee7f13bf321a608dbc1e7b").decode()
    yaml = verify((folder / "config.yaml").read_bytes(),
                  "7a62d38ffbcc87f5f5b588f436b43527d4359788afa2ca2de256b767e4401749").decode()
    for seed in (73001, 73002):
        dest = SCENES + MINN + "_" + str(seed)
        for name in ("floor_plan.npy", "zone_map.npy"):
            arr = (folder / name).read_bytes()
            assert arr == files[SCENES + "building_1015/phoenix_5/" + name]
            files[dest + "/" + name] = arr
        anchor = "randomized_occupancy/RandomizedArrivalDepartureOccupancy:"
        assert gin.count(anchor) == 1
        portable = gin.replace(folder.as_posix(), dest).replace(anchor, anchor + f"\n  seed = {seed}")
        assert "C:/" not in portable and portable.count(dest) == 3
        files[dest + "/config.gin"] = portable.encode()
        files[dest + "/config.yaml"] = yaml.replace(str(T6), SCENES.rstrip("/")).encode()
    # Chỉ bỏ lớp giao tiếp máy chủ. Giữ nguyên các ô điều khiển của notebook.
    policy = "\n\n".join(cells[2:9]).replace(
        "from kaggle_evaluation import smart_buildings_inference_server", "").replace(
        ", smart_buildings_inference_server.Policy", "")
    files["controller.py"] = policy.encode()
    files["LICENSE-HBD.txt"] = archive.read("hvac/policies/v0_baseline/LICENSE")
    key = "research/energy/breakdown.py"
    code = verify(archive.read(key), m["files"][key]).decode().replace("\r", "")
    code = code.split('if __name__')[0].replace("parents[2]", "parent")
    code = code[:code.index("    if policy_type")] + code[code.index("    config = Path"):]
    files["breakdown.py"] = code.encode()
    files["diagnose.py"] = (HERE / "diagnose.py").read_bytes()
    ns = {}
    exec(compile(policy, "controller.py", "exec"), ns)
    changed = {k for k in vars(ns["SubmissionPolicy"]) if k.isupper()}
    assert changed == {"ELECTRIC_WEIGHT"}.union(*GROUPS.values())
    for k in sorted(changed):
        print(k, getattr(ns["SubmissionV6"], k), "→", getattr(ns["SubmissionPolicy"], k))
    manifest = dict(cases=m["cases"], v23c_sha=sha256(src).hexdigest(), t11_manifest=digest,
                    checkpoint_sha=sha256(cp).hexdigest(), jobs=list(jobs(m["cases"])),
                    traces=index["files"], files={k: sha256(v).hexdigest() for k, v in files.items()})
    files["manifest.json"] = json.dumps(manifest, indent=2).encode()
    buffer = BytesIO()
    with ZipFile(buffer, "w") as bundle:
        for k, data in sorted(files.items()):
            if k.endswith(".py") and "/" not in k:
                compile(data, k, "exec")
            bundle.writestr(ZipInfo(k), data)
    payload = lzma.compress(buffer.getvalue())
    print("SHA-256 gói", sha256(payload).hexdigest())
    setup = old[1].replace("t11-occ-", "t12-")
    unpack = '''expected = "%s"
blob = base64.b85decode("""%s""")
if sha256(blob).hexdigest() != expected:
    raise ValueError("Sai SHA-256 gói T12.")
with ZipFile(io.BytesIO(lzma.decompress(blob))) as archive:
    archive.extractall(workspace)
manifest = json.loads((workspace / "manifest.json").read_bytes())
for name, digest in manifest["files"].items():
    if sha256((workspace / name).read_bytes()).hexdigest() != digest:
        raise ValueError(f"Sai SHA-256 tại {name}")
cache = workspace / "cache"
cache.mkdir()
paths = list(inputs.rglob("t11_occupancy_checkpoint.zip"))
if paths:
    checkpoint, = paths
    if sha256(checkpoint.read_bytes()).hexdigest() != manifest["checkpoint_sha"]:
        raise ValueError("Sai SHA-256 checkpoint T11.")
    archive = ZipFile(checkpoint)
    read_trace = archive.read
else:
    header, = inputs.rglob("t11_occupancy_checkpoint.json")
    read_trace = lambda name: (header.parent / name).read_bytes()
for name, digest in manifest["traces"].items():
    data = read_trace(name)
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Sai SHA-256 tại {name}")
    (cache / name.replace("_A.npz", "_74112_v6.npz")).write_bytes(data)
if paths:
    archive.close()
shutil.copyfile(workspace / "manifest.json", output / "t12_manifest.json")
print("Đã kiểm tra gói T12 và 8 ca v6.")''' % (sha256(payload).hexdigest(), base64.b85encode(payload).decode())
    run = '''subprocess.run([python, "-B", "-u", "diagnose.py"], cwd=workspace, env=env,
               check=True, timeout=max(1, deadline-time.time()))
import pandas as pd
from IPython.display import display
display(pd.read_csv(output / "t12_ca.csv"))
display(pd.read_csv(output / "t12_v23c_tru_doi_chung.csv"))
gio = pd.read_csv(output / "t12_gio.csv")
display(gio[gio.arm == "v23c"].pivot(index=["case", "seed"], columns="hour", values="comfort"))'''
    book = nb.v4.new_notebook(metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
    book.cells = [nb.v4.new_markdown_cell("# T12 · Chẩn đoán Bước 1 trên Kaggle CPU\nGắn đầu ra tantranmanh/t11-recovery-v6. Bật Internet để cài thư viện. Dùng Python 3.12 và hai tiến trình. Tám lượt v6 recovery chỉ bổ sung lead_scale sau khi khớp lệnh và số liệu với checkpoint. Bảng theo ca dùng trung bình mỗi bước, bảng theo giờ dùng tổng. Hiệu dương là v23c chịu chi phí cao hơn đối chứng. a = thời gian đón trước, b = biên và trọng số tiện nghi, c = tốc độ học.")]
    for i, source in enumerate([setup, unpack, old[3].replace("T11", "T12"), run]):
        compile(source, f"cell{i}", "exec")
        book.cells.append(nb.v4.new_code_cell(source))
    for i, cell in enumerate(book.cells):
        cell.id = f"t12-{i}"
    nb.validate(book)
    rebuilt = Path(__file__).resolve().parents[2] / "experiments/t12" / TARGET.name
    rebuilt.parent.mkdir(parents=True, exist_ok=True)
    rebuilt.write_bytes(nb.writes(book).encode())
    print("Đã tạo", rebuilt)


if __name__ == "__main__":
    main()
