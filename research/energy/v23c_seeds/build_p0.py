"""Đóng gói P0 riêng, giữ nguyên mã và notebook F."""
import io
import json
import zipfile
import base64
from hashlib import sha256
import nbformat as nb
import build as f

HERE = f.HERE
output = f.ROOT/"notebooks/v23c_p0_1015.ipynb"
stream = io.BytesIO(f.payload())
with zipfile.ZipFile(stream, "a") as z:
    for name in ("p0.py", "test_p0.py", "p0_ref.json"):
        src = (HERE/name).read_text("utf8")
        if name.endswith(".py"):
            compile(src, name, "exec")
        z.writestr(zipfile.ZipInfo(name), src, compress_type=zipfile.ZIP_DEFLATED)
data = stream.getvalue()
init = f.INIT.replace('"test_seeds"', '"test_seeds", "test_p0"')
init = f"EXPECTED = '{sha256(data).hexdigest()}'\nbundle = __import__('base64').b64decode('{base64.b64encode(data).decode()}')\n"+init
execute = f.EXECUTE.replace('code / "benchmark.py", BUDGET, WORKERS','code / "p0.py"')
book = nb.v4.new_notebook(metadata={"kernelspec":dict(name="python3", display_name="Python 3", language="python")})
book.cells.append(nb.v4.new_markdown_cell("# P0 · Minneapolis 1015\nBốn seed, mỗi lượt 2.016 bước. Ghi theo giờ đo từ 03:00 đến hết mốc 10:00. Đối chiếu biên nhận F. Không nộp bài."))
config = "\n".join(l for l in f.CONFIG.splitlines() if not l.startswith(("WORKERS","BUDGET")))
for src in (config, init, f.SETUP, execute):
    src = src.replace("v23c_seeds","v23c_p0_1015")
    compile(src, "cell", "exec")
    book.cells.append(nb.v4.new_code_cell(src))
for i,cell in enumerate(book.cells):
    cell.id = f"p0-{i}"
nb.validate(book)
output.write_text(nb.writes(book)+"\n","utf8",newline="\n")
print("Đã đóng gói", output)
