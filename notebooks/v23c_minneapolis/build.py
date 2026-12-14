"""Đóng gói notebook tự chứa từ gói T10 đã khóa. Không chạy mô phỏng.

Cách dùng: python build.py đường-dẫn/t10_input.zip
"""
import base64
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
import sys
import tarfile
import textwrap
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "10189cb6da7ea25d249761b38000ed54fcc9a299d6ab456245f1e950a4cc1f11"
KEEP = ("starter-kit/", "hvac/__init__.py", "hvac/common/", "hvac/policies/v0_baseline/", "hvac/policies/v1_modular/",
        "hvac/policies/v2_hot_guard/", "hvac/policies/v3_cma/", "hvac/policies/v6_preflush/",
        "research/energy/breakdown.py", "scenarios/building_1015/minneapolis_2/")


def bundle(path):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("Gói T10 khác bản đã khóa.")
    files = {}
    with ZipFile(io.BytesIO(raw)) as archive:
        manifest = json.loads(archive.read("t10_manifest.json"))["files"]
        for name in sorted(archive.namelist()):
            if not name.startswith(KEEP) or "/weather/csv/" in name and not name.endswith("/minneapolis.csv"):
                continue
            files[name] = archive.read(name)
            if sha256(files[name]).hexdigest() != manifest[name]:
                raise ValueError(f"Sai SHA-256: {name}")
    files["study.py"] = (HERE / "study.py").read_bytes().replace(b"\r\n", b"\n")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return lzma.compress(buffer.getvalue(), preset=9 | lzma.PRESET_EXTREME)


INTRO = """# v23c ở Minneapolis · Nhóm tham số nào làm mất tiện nghi?

**Cách chạy:** chọn CPU, bật Internet, bấm **Save & Run All**. Không cần gắn Dataset. Notebook không nộp bài.

Ở `building_1015/minneapolis_2`, v23c tiết kiệm năng lượng và carbon so với v6 nhưng tiện nghi xấu đi gần bằng phần tiết kiệm đó. Notebook chạy v6, v23c và bốn biến thể. Mỗi biến thể là v23c với **một nhóm tham số trả về v6**.

| Cấu hình | Trả về v6 |
|---|---|
| `khoi_dong` | `LEAD_BASE_HOURS`, `LEAD_HOURS_PER_K` |
| `bien_an_toan` | `BASE_MARGIN`, `MARGIN_SIGMA` |
| `toc_do_hoc` | `GAIN_RATE`, `DISTURBANCE_RATE` |
| `trong_so` | `COMFORT_W_PER_K`, `ELECTRIC_WEIGHT` |

Tổng cộng 12 lượt: 6 cấu hình × 2 seed người (73001, 73002), mỗi lượt 2.016 bước (7 ngày).

**Tiêu chí đặt trước khi chạy.** Một biến thể *đạt* khi ở cả hai seed, tiện nghi ăn mất không quá 25% phần tiết kiệm so với v6 **và** điểm thấp hơn v23c. Đây là ca đã dùng để tinh chỉnh, nên kết quả chỉ giúp tìm nguyên nhân. Biến thể đạt vẫn phải kiểm tra trên tòa khác trước khi nộp.

Nguồn HBD của nmindui (Apache-2.0)."""

SETUP = '''from hashlib import sha256
import base64
import io
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

output = Path("/kaggle/working")
if sys.platform != "linux" or not output.is_dir():
    raise RuntimeError("Hãy mở notebook này trên Kaggle.")
workspace = Path(tempfile.mkdtemp(prefix="v23c-mn-"))
'''

UNPACK = '''# Mã và dữ liệu đã nén. Không cần sửa ô này.
payload = base64.b64decode("""
%s
""")
if sha256(payload).hexdigest() != "%s":
    raise ValueError("Dữ liệu nhúng bị thay đổi.")
with tarfile.open(fileobj=io.BytesIO(lzma.decompress(payload))) as archive:
    archive.extractall(workspace, filter="data")
scenario = workspace / "scenarios/building_1015/minneapolis_2"
for name in ("config.gin", "config.yaml"):
    path = scenario / name
    path.write_text(path.read_text(encoding="utf-8").replace("@T10_SCENARIO@", scenario.as_posix()), encoding="utf-8")
print("Đã giải nén và kiểm tra dữ liệu.")
'''

INSTALL = '''python = sys.executable if sys.version_info[:2] == (3, 12) else shutil.which("python3.12")
if not python:
    raise RuntimeError("Cần Python 3.12 cho bộ mô phỏng đã khóa phiên bản.")
packages = [
    "numpy==2.0.2", "numba==0.60.0", "pandas==2.3.3", "matplotlib==3.10.0",
    "gymnasium==1.2.0", "gin-config==0.5.0", "opencv-python-headless==4.13.0.92",
    "protobuf==5.29.5", "pillow==11.3.0", "pytz==2025.2", "holidays==0.95",
    "plotly==5.24.1", "scipy==1.16.3", "scikit-learn==1.6.1", "pyyaml==6.0.3",
    "absl-py==1.4.0", "seaborn==0.13.2", "importlib_resources==7.1.0",
    "imageio==2.37.3", "tqdm==4.67.3",
]
deps = workspace / "python-deps"
clean = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
subprocess.run([sys.executable, "-m", "pip", "--python", python, "install", "-q", "--disable-pip-version-check",
                "--target", str(deps), *packages], env=clean, check=True)
env = dict(clean, PYTHONPATH=os.pathsep.join(map(str, (workspace, workspace / "starter-kit", deps))),
           PYTHONHASHSEED="0", PYTHONNOUSERSITE="1", NUMBA_NUM_THREADS="1", NUMBA_THREADING_LAYER="workqueue",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
           WRAPT_DISABLE_EXTENSIONS="true", MPLBACKEND="Agg")
print("Đã cài thư viện.")
'''

RUN = '''free_gib = os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1024**3
slots = max(1, min(len(os.sched_getaffinity(0)), int(free_gib // 4)))
print(f"RAM trống {free_gib:.1f} GiB, chạy {slots} lượt cùng lúc.")
subprocess.run([python, "-X", "utf8", "-u", "study.py", "main", str(output), str(slots)],
               cwd=workspace, env=env, check=True)
'''

SHOW = '''import pandas as pd
from IPython.display import display

result = json.loads((output / "v23c_minneapolis_result.json").read_text(encoding="utf-8"))
print("1. So với biên nhận T6 (điểm lệch nên gần 0)")
checks = pd.DataFrame(result["t6_checks"])
display(checks)
trusted = checks.same_occupancy.all() and (checks.score_diff_pct.abs() < 0.01).all()
if not trusted:
    print("CẢNH BÁO: khác kết quả T6. Chưa dùng bảng dưới để kết luận.")
if result["guarded"]:
    print("CẢNH BÁO: bộ điều khiển gặp lỗi và lặp lệnh cũ ở", result["guarded"])

print("\\n2. Kết quả từng lượt")
names = dict(config="Cấu hình", seed="Seed", score="Điểm", vs_v6_pct="So với v6 (%)", vs_v23c_pct="So với v23c (%)",
             comfort_share_pct="Tiện nghi ăn mất (%)", comfort_recovered_pct="Tiện nghi lấy lại (%)",
             comfort_first_2h="Tiện nghi 6–8h", comfort_rest="Tiện nghi giờ khác", cold_people_k="Người·K bị lạnh",
             hot_people_k="Người·K bị nóng", prestart_hours="Giờ chạy trước 6h")
display(pd.DataFrame(result["rows"])[list(names)].rename(columns=names).round(6))

print("\\n3. Theo tiêu chí đặt trước")
for name, verdict in result["verdicts"].items():
    print(f"   {name}: {verdict}")
shutil.make_archive(str(output / "v23c_minneapolis_output"), "zip", output / "v23c_minneapolis_runs")
print("\\nTải về: v23c_minneapolis_result.json, v23c_minneapolis_table.csv, v23c_minneapolis_output.zip")
'''


def build(path):
    payload = bundle(path)
    text = "\n".join(textwrap.wrap(base64.b64encode(payload).decode(), 4000))
    cells = []
    for i, source in enumerate((INTRO, SETUP, UNPACK % (text, sha256(payload).hexdigest()), INSTALL, RUN, SHOW)):
        cell = dict(cell_type="code" if i else "markdown", id=f"v23c-mn-{i}", metadata={}, source=source.splitlines(True))
        if i:
            compile(source, f"<ô {i}>", "exec")
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)
    book = dict(nbformat=4, nbformat_minor=5, cells=cells, metadata=dict(
        kernelspec=dict(display_name="Python 3", language="python", name="python3"),
        language_info=dict(name="python", version="3.12")))
    target = HERE.parents[1] / "experiments/v23c_minneapolis.ipynb"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(target, f"{target.stat().st_size / 1024**2:.2f} MiB", sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    build(sys.argv[1])
