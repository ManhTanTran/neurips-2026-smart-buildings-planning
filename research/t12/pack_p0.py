"""Dựng notebook P0 từ gói ABCD đã chạy. Không nạp simulator."""
import base64
import csv
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo
import nbformat as nb
import numpy as np

from p0 import JOBS, PARTS, ROOT

original = ROOT / "t12_abcd_cpu.ipynb"
assert sha256(original.read_bytes()).hexdigest() == "dfe77d43962f94826019cd5e4977025753e342aa6c640445973d87575531ceef"
book = nb.read(original, 4)
cell = book.cells[2].source
packed = base64.b85decode(cell.split('"""')[1])
assert sha256(packed).hexdigest() == cell.split('"')[1]
with ZipFile(io.BytesIO(lzma.decompress(packed))) as z:
    files = {name:z.read(name) for name in z.namelist()}
prev = json.loads(files.pop("manifest.json"))
for name, data in list(files.items()):
    assert sha256(data).hexdigest() == prev["files"][name]
    if name == "extended.py" or ("/training_scenarios/" in name and "/minneapolis_2_" not in name):
        del files[name]
# Chỉ thêm điểm gắn bộ ghi vào hàm chấm riêng của T12.
src = files["breakdown.py"].decode()
anchor = "        obs, _ = env.reset()"
assert src.count(anchor) == 1
files["breakdown.py"] = src.replace(anchor, anchor + "\n        record.attach(env.building.simulator)").encode()
files["p0.py"] = (ROOT / "p0.py").read_bytes()
for name in ("controller.py", "diagnose.py"):
    assert sha256(files[name]).hexdigest() == prev["files"][name]
for name, content in files.items():
    if name.endswith(".py") and "/" not in name:
        compile(content, name, "exec")
inputs = (Path(__file__).resolve().parents[2] / "experiments/T12-step1/abcd-results")
index = list(csv.DictReader((ROOT / "kiem_tra_abcd.csv").read_text("utf-8-sig").splitlines()))
baseline = {}
for seed, arm in JOBS:
    cfg = files[f"starter-kit/smart_buildings/training_scenarios/building_1015/minneapolis_2_{seed}/config.gin"].decode()
    assert f"  seed = {seed}\n" in cfg
    for key in ("floor_plan_filepath","zone_map_filepath","weather_csv_path"):
        path = re.search(rf"""^{key} = ["']([^"']+)""", cfg, re.M)[1]
        assert "starter-kit/" + path in files
    row, = [x for x in index if int(x["seed"]) == seed and x["arm"] == arm]
    path = inputs / f"building_1015__minneapolis_2_{seed}_{arm}.npz"
    assert sha256(path.read_bytes()).hexdigest() == row["sha256"]
    with np.load(path) as f:
        assert int(f["steps"]) == 2016 and int(f["seed"]) == seed
        ref = {k:str(f[k]) for k in ("initial_sha","people_sha","occupancy_sha","action_sha")}
        for k in ("initial_sha","people_sha","occupancy_sha"):
            assert ref[k] == row[k]
        ref.update({k:float(f[k].mean()) for k in PARTS})
        ref["source_sha"] = row["sha256"]
        for n in (4,2016):
            ref[f"commands_{n}"] = sha256("".join(f["commands"][:n]).encode("ascii")).hexdigest()
        baseline[f"{seed}_{arm}"] = ref
manifest = dict(jobs=JOBS, baseline=baseline, v23c_sha=prev["v23c_sha"],
                files={k:sha256(v).hexdigest() for k,v in files.items()})
files["manifest.json"] = json.dumps(manifest, indent=2).encode()
buf = io.BytesIO()
with ZipFile(buf, "w") as z:
    for k, data in sorted(files.items()):
        z.writestr(ZipInfo(k), data)
payload = lzma.compress(buf.getvalue())
cell = cell.replace(cell.split('"')[1],sha256(payload).hexdigest()).replace(
    cell.split('"""')[1],base64.b85encode(payload).decode())
book.cells[2].source = cell.replace("t12_manifest.json","p0_manifest.json").replace(
    "T12 và danh sách 20 lượt","P0 và 4 đối chứng")
book.cells[0].source = """# T12 · P0 · Minneapolis 1015
Kaggle CPU riêng tư, bật Internet để cài thư viện. Mỗi seed 73001, 73002 chạy v23c và a trong 7 ngày.
Thử 4 bước cả 4 nhánh trước khi chấm dài. Kiểm tra lệnh và điểm theo phiên ABCD.
Giờ đo sau lệnh 5 phút. Sai số bằng thực đo trừ dự báo. Công suất phòng tính bằng W nhiệt.
Bảng hiệu lấy v23c trừ a. Giá trị dương của comfort_micro nghĩa là a giảm phạt."""
book.cells[4].source = book.cells[4].source.split("display(pd.")[0].replace("extended.py","p0.py") + '''
delta = pd.read_csv(output / "v23c_tru_a.csv")
morning = delta[(delta.start_min == 360) & (delta.end_min == 480)]
print("Các phòng có chênh lệch phạt lớn nhất từ 06 đến 08 giờ, đơn vị phần triệu điểm tuần")
for seed, group in morning.groupby("seed"):
    print("Seed", seed)
    display(group.loc[group.comfort_micro.abs().nlargest(10).index])
'''
for c in book.cells[1:]:
    compile(c.source, "cell", "exec")
nb.validate(book)
out = ROOT / "t12_p0_cpu.ipynb"
rebuilt = Path(__file__).resolve().parents[2] / "experiments/t12" / out.name
rebuilt.parent.mkdir(parents=True, exist_ok=True)
rebuilt.write_bytes(nb.writes(book).encode())
assert out.stat().st_size < 1000000
print("Đã tạo gói",out.stat().st_size,"byte · SHA-256",sha256(out.read_bytes()).hexdigest())
