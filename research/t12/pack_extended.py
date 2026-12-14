"""Gói CPU bổ sung, dùng dữ liệu đã tải hai lần từ phiên bản 1."""
import base64
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo

import nbformat as nb
import numpy as np

from build import TARGET, SCENES
from extended import CASES, PLAN, TESTS, HASHES, dx

base = (Path(__file__).resolve().parents[2] / "experiments/T12-step1")
assert sha256(TARGET.read_bytes()).hexdigest() == "6c92b3fcbe00eb5e9b74bfabad256c36d164ad9dbddfbfb7c0a6a3e86a0e23fb"
book = nb.read(TARGET, 4)
source = book.cells[2].source
blob = base64.b85decode(source.split('"""')[1])
assert sha256(blob).hexdigest() == source.split('"')[1]
with ZipFile(io.BytesIO(lzma.decompress(blob))) as z:
    files = {k: z.read(k) for k in z.namelist()}
raw = files.pop("manifest.json")
assert raw == (base / "results/t12_manifest.json").read_bytes() == (base / "recheck/t12_manifest.json").read_bytes()
m = json.loads(raw)
m.update(jobs=PLAN, tests=TESTS, controls={}, cases=CASES)
for k, data in list(files.items()):
    assert sha256(data).hexdigest() == m["files"][k]
    if k.startswith(SCENES) and not any(case in k for case, seed in CASES):
        del files[k]
    elif dx.MINN in k and k.endswith(("config.gin", "config.yaml")):
        files[k] = data.replace(SCENES.encode(), SCENES.removeprefix("starter-kit/").encode())
for case, seed in CASES:
    scenario = case if seed == 74112 else f"{case}_{seed}"
    gin = files[SCENES + scenario + "/config.gin"].decode()
    assert f"  seed = {seed}\n" in gin
    for key in ("floor_plan_filepath", "zone_map_filepath", "weather_csv_path"):
        path = re.search(rf"""^{key} = ["']([^"']+)""", gin, re.M)[1]
        assert "starter-kit/" + path in files, path
    if seed != 74112:
        continue
    ref = {}
    for arm in ("v6", "v23c"):
        name = dx.tag(case, seed, arm) + ".npz"
        path = base / "results" / name
        ref[arm] = sha256(path.read_bytes()).hexdigest()
        assert ref[arm] == sha256((base / "recheck" / name).read_bytes()).hexdigest()
        with np.load(path) as f:
            dx.check(f, 2880)
            assert int(f["seed"]) == seed
            for k in HASHES:
                assert ref.setdefault(k, str(f[k])) == str(f[k])
            if arm == "v6":
                counts = f["people"]
            np.testing.assert_array_equal(counts, f["people"])
    ref["first_four"] = counts[:4].tolist()
    m["controls"][case] = ref
    print("Đã xác minh SHA-256, quan sát và số người", case)
code = files["diagnose.py"].decode()
code = code[:code.index('    if recovery:\n        with np.load') if '\r' not in code else code.index('    if recovery:\r\n        with np.load')]
code = code.replace("def worker(case, seed, arm):", "def worker(case, seed, arm, short):").replace(
    "n = 2880 if recovery else 2016", "n = 4 if short else (2880 if recovery else 2016)")
code += '''    folder = OUT / "thu" if short else OUT
    np.savez_compressed(folder / (tag(case, seed, arm) + ".npz"), **data)

'''
original = files["diagnose.py"].decode()
code += original[original.index("def export("):original.index("def summarize(")]
files["diagnose.py"] = code.encode()
files["extended.py"] = TARGET.with_name("extended.py").read_bytes()
for k in ("diagnose.py", "extended.py", "controller.py"):
    compile(files[k], k, "exec")
assert len(PLAN) == len(set(PLAN)) == 20 and len(TESTS) == 4
m["files"] = {k: sha256(v).hexdigest() for k, v in files.items()}
files["manifest.json"] = json.dumps(m, indent=2).encode()
buf = io.BytesIO()
with ZipFile(buf, "w") as z:
    for k, data in sorted(files.items()):
        z.writestr(ZipInfo(k), data)
packed = lzma.compress(buf.getvalue())
source = source.replace(source.split('"')[1], sha256(packed).hexdigest())
source = source.replace(source.split('"""')[1], base64.b85encode(packed).decode())
source = source[:source.index("cache = workspace")] + source[source.index("shutil.copyfile"):]
book.cells[2].source = source.replace("và 8 ca v6", "và danh sách 20 lượt")
book.cells[0].source = """# T12 · Bước 1 · Bốn nhóm hằng số
CPU riêng tư. Chạy thử nhóm d bốn bước trên cả bốn cặp ca và seed trước khi chạy dài.
Nhóm a trả thời gian đón trước về v6, b trả biên và trọng số tiện nghi, c trả tốc độ học, d chỉ trả ELECTRIC_WEIGHT.
Đối chứng recovery được kiểm tra theo dấu vân tay và ghép sau khi tải kết quả."""
book.cells[4].source = book.cells[4].source.split("display(pd.")[0].replace("diagnose.py", "extended.py") + 'display(pd.read_csv(output / "t12_khung.csv"))'
for cell in book.cells[1:]:
    compile(cell.source, "cell", "exec")
nb.validate(book)
out = TARGET.with_name("t12_abcd_cpu.ipynb")
rebuilt = Path(__file__).resolve().parents[2] / "experiments/t12" / out.name
rebuilt.parent.mkdir(parents=True, exist_ok=True)
rebuilt.write_bytes(nb.writes(book).encode())
assert out.stat().st_size < 1000000
print("SHA-256 notebook", sha256(out.read_bytes()).hexdigest())
