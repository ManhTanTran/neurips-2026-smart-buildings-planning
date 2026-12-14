"""Tạo notebook riêng cho 10 lượt Minneapolis từ gói đã khóa của phiên bản 1."""
import base64
import io
import json
import lzma
import re
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import nbformat as nb

from build import TARGET, SCENES
from diagnose import MINN

book = nb.read(TARGET, as_version=4)
source = book.cells[2].source
blob = base64.b85decode(source.split('"""')[1])
assert sha256(blob).hexdigest() == source.split('"')[1]
with ZipFile(io.BytesIO(lzma.decompress(blob))) as z:
    files = {k: z.read(k) for k in z.namelist()}
m = json.loads(files.pop("manifest.json"))
for k, data in list(files.items()):
    assert sha256(data).hexdigest() == m["files"][k]
    if k.startswith(SCENES) and MINN not in k:
        del files[k]
    elif k.endswith(("config.gin", "config.yaml")):
        files[k] = data.replace(SCENES.encode(), SCENES.removeprefix("starter-kit/").encode())
m["jobs"] = [j for j in m["jobs"] if j[0] == MINN]
m["cases"] = []
assert len(m["jobs"]) == 10
for case, seed, arm in m["jobs"]:
    name = SCENES + case + "_" + str(seed) + "/config.gin"
    gin = files[name].decode()
    assert f"  seed = {seed}\n" in gin
    for key in ("floor_plan_filepath", "zone_map_filepath", "weather_csv_path"):
        path = re.search(rf"""^{key} = ["']([^"']+)""", gin, re.M)[1]
        assert "starter-kit/" + path in files, path
    assert "starter-kit/" not in gin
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
book.cells[2].source = source.replace("và 8 ca v6", "cho hai seed Minneapolis")
book.cells[0].source = """# T12 · Bước 1 · Minneapolis
Chỉ chạy 10 lượt trên CPU, bật Internet để cài thư viện. Không cần gắn dữ liệu.
Hiệu dương nghĩa là v23c có chi phí cao hơn đối chứng. Nhóm a là thời gian đón trước, b là biên và trọng số tiện nghi, c là tốc độ học."""
for cell in book.cells[1:]:
    compile(cell.source, "cell", "exec")
nb.validate(book)
out = TARGET.with_name("t12_minneapolis_cpu.ipynb")
rebuilt = Path(__file__).resolve().parents[2] / "experiments/t12" / out.name
rebuilt.parent.mkdir(parents=True, exist_ok=True)
rebuilt.write_bytes(nb.writes(book).encode())
assert out.stat().st_size < 1000000
print("Đã kiểm tra đường dẫn của 10 lượt", sha256(out.read_bytes()).hexdigest())
