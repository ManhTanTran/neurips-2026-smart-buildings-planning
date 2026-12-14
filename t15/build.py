"""Đóng gói riêng cho Kaggle CPU, chỉ đọc các hiện vật T11."""
import os
import base64, io, json, lzma, sys, zipfile
from hashlib import sha256
from pathlib import Path
import numpy as np

REFS = Path("references")
BOOK = Path("../kaggle_submission/v23a_regime_full.ipynb")
SHA = "c9ccdac6bf2820c5c60090684661b548231643944c6c503047f1e66bcb024d6c"
CASES = ["building_" + s for s in "1006/atlanta_6 1007/singapore_1 1013/phoenix_3 1015/phoenix_5 1021/fairbanks_2 1022/atlanta_3 1028/singapore_4 1030/fairbanks_1".split()]


def cells(path):
    return ["".join(c["source"]) for c in json.loads(path.read_bytes())["cells"]]


def traces(label):
    z = zipfile.ZipFile(REFS / (label + ".zip"))
    header = json.loads(z.read("t11_occupancy_checkpoint.json"))
    result = {}
    for name, digest in header["files"].items():
        data = z.read(name)
        assert sha256(data).hexdigest() == digest
        a = dict(np.load(io.BytesIO(data)))
        assert a["seed"] == 74112 and a["steps"] == 2880 and a["arm"] == "A"
        result[str(a["case"])] = a
    assert sorted(result) == CASES
    return result, header["manifest_sha"]


def sources():
    assert sha256(BOOK.read_bytes()).hexdigest() == SHA
    b = cells(BOOK)
    t = cells(REFS / "t11_v23a_1p5k.ipynb")
    # Chỉ bỏ giao diện máy chủ suy luận, giữ nguyên phần tính lệnh.
    code = "\n".join(b[2:9] + ["B0 = SubmissionPolicy\nV6Policy = SubmissionV6", t[15], t[17],
                              "T11 = SubmissionPolicy"])
    return code.replace("from kaggle_evaluation import smart_buildings_inference_server", "").replace(
        ", smart_buildings_inference_server.Policy", "")


def build(mode):
    old = cells(Path(os.environ["T15_T11_BOOK"]))
    blob = base64.b64decode(old[2].split('"""')[1])
    assert sha256(blob).hexdigest() == "afcaf33bc95966418db0eea9b2f4137b8bfa7f4d1aad8c718c8862411503e00a"
    z = zipfile.ZipFile(io.BytesIO(lzma.decompress(blob)))
    raw = z.read("t11_occupancy_manifest.json")
    m = json.loads(raw)
    base, digest = traces("v23a")
    assert sha256(raw).hexdigest() == digest and m["v23a_book_sha256"] == SHA
    v6, _ = traces("v6")
    keys = ["initial_sha", "people_sha", "occupancy_sha"]
    ref = {}
    for case, a in base.items():
        assert all(np.array_equal(a[k], v6[case][k]) for k in keys + ["people"])
        ref[case] = {k: str(a[k]) for k in keys}
        active = np.flatnonzero((a["people"]>0)&(a["hour"]>=6)&(a["hour"]<19))[0]
        end = (active//288+1)*288
        ref[case]["prefix"] = sha256("".join(a["commands"][:end]).encode()).hexdigest()
        ref[case]["first"] = list(a["commands"][:4])
    files = {k: z.read(k) for k in m["files"] if k.startswith(("starter-kit/", "research/energy/"))}
    assert all(sha256(v).hexdigest() == m["files"][k] for k,v in files.items())
    files.update({"base.py": sources().encode(), "ref.json": json.dumps(ref).encode()})
    for name in ["run.py"] + ([] if mode == "smoke" else ["policy.py","trial.py"]):
        files[name] = Path(name).read_bytes()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as out:
        for k,v in files.items():
            out.writestr(k,v)
        out.writestr("t15.json", json.dumps(dict(cases=CASES, files={k:sha256(v).hexdigest() for k,v in files.items()})))
    packed = lzma.compress(buf.getvalue())
    setup = old[2].replace("t11_occupancy_manifest.json","t15.json").replace("T11","T15")
    setup = setup[:setup.index("expected")] + f'expected = "{sha256(packed).hexdigest()}"\nblob = base64.b64decode("""\n' + base64.encodebytes(packed).decode() + setup[setup.rindex('"""'):]
    title = "T15 " + mode.capitalize() + " CPU"
    dest = Path("tmp") / mode
    dest.mkdir(exist_ok=True, parents=True)
    code = [old[1].replace("t11-occ","t15"), setup, old[3].replace("T11","T15"),
            f'subprocess.run([python, "-Bu", "run.py", "{mode}"], cwd=workspace, env=env, check=True)']
    nb = dict(nbformat=4, nbformat_minor=4, metadata=dict(kernelspec=dict(name="python3",display_name="Python 3",language="python")), cells=[
        dict(cell_type="code", metadata={}, outputs=[], execution_count=None, source=s.splitlines(True)) for s in code])
    (dest/"t15.ipynb").write_text(json.dumps(nb,ensure_ascii=False),encoding="utf8")
    meta = dict(id="tantranmanh/"+title.lower().replace(" ","-"), title=title, code_file="t15.ipynb",
                language="python",kernel_type="notebook",is_private=True,enable_gpu=False,enable_internet=True,
                dataset_sources=[],competition_sources=[],kernel_sources=[])
    (dest/"kernel-metadata.json").write_text(json.dumps(meta))
    print("Đã xác minh 8 ca và đóng gói",mode)


if __name__ == "__main__":
    build(sys.argv[1])
