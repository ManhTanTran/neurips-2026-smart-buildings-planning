"""Đóng gói nguồn độc lập, không nhập registry hay trình chạy riêng của Windows."""
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import nbformat as nb

ROOT = Path(__file__).resolve().parents[3]
sources = ["hvac/__init__.py", "hvac/common/__init__.py", "hvac/policies/v0_baseline/LICENSE",
           "hvac/policies/v0_baseline/SOURCE.md", "reports/tracks/t6_synthetic_manifest.json",
           "research/energy/generate_t6.py"]
for folder in ("v1_modular", "v2_hot_guard", "v3_cma", "v6_preflush", "v20_t6_base"):
    sources.extend(p.relative_to(ROOT).as_posix() for p in (ROOT/"hvac/policies"/folder).glob("*.py"))
sources.extend(f"research/energy/v23c_rls/{name}.py" for name in
               ("cases", "policy", "benchmark", "metrics", "rollout"))
buffer = BytesIO()
with ZipFile(buffer, "w") as z:
    for name in sorted(sources):
        z.writestr(ZipInfo(name), (ROOT/name).read_bytes().replace(b"\r\n", b"\n"),
                   compress_type=ZIP_DEFLATED)
blob = buffer.getvalue()
token = sha256(blob).hexdigest()
book = nb.v4.new_notebook(metadata={"kernelspec":dict(name="python3", language="python",
                                                     display_name="Python 3")})


def cell(source, markdown=False):
    create = nb.v4.new_markdown_cell if markdown else nb.v4.new_code_cell
    c = create(source.strip())
    c.id = f"v23c-rls-{len(book.cells)}"
    book.cells.append(c)


cell("""# v23c_rls · Nhận dạng nhiệt theo zone
Chọn Kaggle CPU và bật Internet. Mã nghiên cứu, policy và manifest đã nhúng. Starter-kit, Python 3.12 và thư viện được cài trong môi trường riêng theo lockfile. Không cần checkout của dự án.

- `smoke` kiểm tra đường chạy 96 bước mỗi nhánh, loại khỏi số liệu train.
- `screen` chạy v23c trước trên bốn ca × 2.016 bước, đo MAE, rồi chạy vòng kín và khóa cấu hình.
- `confirm` dùng lại sàng và chấm trọn 10 ca × 2 seed × 2 nhánh. Dùng `LIMIT` để giới hạn số lượt mới, 0 chạy hết. Chạy lại cell cuối để tiếp tục.
- `dev_14` chạy sau train. Gắn thư mục chứa `splits-v2.yaml` và `scenarios/<tòa>/<dải>/` của dự án. Cần đủ 14 ca × 8.640 bước × 2 nhánh.
- Để đổi phiên, tải ZIP kết quả rồi gắn lại qua Kaggle Input và đặt `RESUME`. Chỉ dùng ZIP cùng phiên bản mã. Không dùng smoke làm xác nhận.""", True)
cell("""
STAGE = "smoke"
LIMIT = 0
RESUME = ""
DEV = "/kaggle/input/dev-14"
""")
cell("### Giải nén mã nguồn và khôi phục biên nhận", True)
cell(f"""
import base64, hashlib, io, json, os, shutil, subprocess, sys, tarfile, zipfile
from pathlib import Path
TOKEN = "{token}"
SOURCE = "{b64encode(blob).decode()}"
""" + """
WORK = Path("/kaggle/working")
TEMP = Path("/tmp") / ("v23c_rls_" + TOKEN[:12])
SRC = TEMP / "src"
STARTER = TEMP / "starter"
OUT = WORK / "v23c_rls"
OUT.mkdir(parents=True, exist_ok=True)
blob = base64.b64decode(SOURCE)
assert hashlib.sha256(blob).hexdigest() == TOKEN
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    z.extractall(SRC)
if RESUME:
    with zipfile.ZipFile(RESUME) as z:
        for name in z.namelist():
            if name == Path(name).name and name.startswith("v23c_rls_") and name.endswith(".json"):
                path = OUT / name
                if not path.exists():
                    path.write_bytes(z.read(name))
print("Đã bung mã nguồn", TOKEN)
""")
cell("### Cài môi trường độc lập và kiểm tra nguồn dữ liệu", True)
cell("""
commit = json.loads((SRC / "reports/tracks/t6_synthetic_manifest.json").read_text())["starter_commit"]
if not (STARTER / "uv.lock").exists():
    archive = TEMP / "starter.tar.gz"
    url = f"https://codeload.github.com/smart-buildings-2026/starter-kit/tar.gz/{commit}"
    subprocess.run(["curl", "-fsSL", "--retry", "4", url, "-o", str(archive)], check=True)
    with tarfile.open(archive) as tf:
        assert all(p.name.split("/")[0] == "starter-kit-"+commit for p in tf)
        tf.extractall(TEMP, filter="data")
    (TEMP / ("starter-kit-"+commit)).rename(STARTER)
if not shutil.which("uv"):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv"], check=True)
env = dict(os.environ, PYTHONPATH=str(SRC), PYTHONUTF8="1", OMP_NUM_THREADS="1",
           OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
env.pop("VIRTUAL_ENV", None)
subprocess.run(["uv", "sync", "--frozen", "--no-dev", "--python", "3.12"], cwd=STARTER, env=env, check=True)
PY = STARTER / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
check = "from research.energy.v23c_rls.benchmark import *; preflight(Path.cwd())"
subprocess.run([str(PY), "-c", check], cwd=STARTER, env=env, check=True)
print("Đã sẵn sàng chạy trên CPU.")
""")
cell("""### Chạy benchmark và tải kết quả
MAE tính theo zone và thời điểm phát dự báo. `startup` là lúc đã kích hoạt trước giờ tiện nghi, `occupied` theo cảm biến người. `eligible` là các zone đang cần làm mát có độ tin cậy dương. Giữ nguyên lệnh gần nhất và nhiệt ngoài cho dự báo sáu bước. Điểm thấp hơn tốt hơn. Cột `morning` và `rest` chia cho tổng số bước cả lượt. Bootstrap ghép theo tòa. Trọng số T6 được tính lại với nền v23c.""", True)
cell("""
from IPython.display import FileLink, display
cmd = [str(PY), "-m", "research.energy.v23c_rls.benchmark", str(STARTER), str(OUT),
       STAGE, str(LIMIT), DEV, TOKEN]
try:
    subprocess.run(cmd, cwd=STARTER, env=env, check=True)
finally:
    if OUT.with_suffix(".zip").exists():
        display(FileLink("v23c_rls.zip"))
summary = json.loads((OUT / "v23c_rls_summary.json").read_text())
print(json.dumps(summary, ensure_ascii=False, indent=2))
""")
nb.validate(book)
for i, c in enumerate(book.cells):
    if c.cell_type == "code":
        compile(c.source, f"cell_{i}", "exec")
target = ROOT / "notebooks/v23c_rls.ipynb"
target.parent.mkdir(exist_ok=True)
target.write_text(nb.writes(book)+"\n", encoding="utf-8", newline="\n")
print("Đã đóng gói", target, token)
