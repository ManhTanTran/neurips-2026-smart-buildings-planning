"""Đóng gói mã cần thiết và bộ đo của dự án thành notebook độc lập."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sources = {}


def add(path):
    sources[path.relative_to(ROOT).as_posix()] = path.read_text(encoding="utf8")


for directory in ("v1_modular", "v2_hot_guard", "v3_cma", "v6_preflush", "v20_t6_base"):
    for path in sorted((ROOT / "hvac/policies" / directory).glob("*.py")):
        add(path)
for file in ("hvac/__init__.py", "hvac/common/__init__.py", "hvac/policies/v0_baseline/LICENSE",
             "hvac/policies/v0_baseline/SOURCE.md", "reports/tracks/t6_synthetic_manifest.json",
             "research/energy/generate_t6.py"):
    add(ROOT / file)
for path in sorted(HERE.glob("*.py")):
    if path.name != "build.py":
        add(path)
# Giữ nguyên vòng đo breakdown, loại phụ thuộc notebook Hot Loop và CLI Windows.
meter = (HERE.parent / "breakdown.py").read_text(encoding="utf8")
meter = meter.split("from research.occupancy.base_policy")[0] + "STARTER = None\n\n\ndef run(" + (
    meter.split("def run(")[1].split('if __name__')[0].replace("policy_type=ColdTankPolicy", "policy_type"))
sources["research/energy/v23c_lead/meter.py"] = meter
for key, data in sources.items():
    if key.endswith(".py"):
        compile(data, key, "exec")
payload = zlib.compress(json.dumps(sources, sort_keys=True, ensure_ascii=False).encode(), 9)
cells = []


def cell(text, kind="code"):
    if kind == "code":
        compile(text, "ô notebook", "exec")
    cells.append(dict(cell_type=kind, id=f"lead-{len(cells)}", metadata={},
                      source=text.strip().splitlines(True),
                      **(dict(outputs=[], execution_count=None) if kind == "code" else {})))


cell("""# v23c_lead · Thời điểm bắt đầu làm lạnh
Chọn Kaggle CPU và bật Internet để lấy starter kit đúng commit cùng môi trường uv. Mã thử nghiệm và manifest đã nhúng. Chạy tuần tự **smoke → screen → confirm → dev** bằng cách đổi giai đoạn và chạy lại. Smoke chỉ kiểm tra kết nối trong 48 bước, tách khỏi điểm train. Sàng chạy v23c trước rồi so hai biến thể trên 4 ca. Xác nhận dùng khóa sàng, đủ 10 ca × 2 seed, 2.016 bước. Dev tùy chọn cần dữ liệu riêng và 8.640 bước mỗi ca.

Để chia lô, đặt số lượt mới tối đa. Tiếp tục trong cùng phiên hoặc đính kèm ZIP kết quả phiên trước và đặt đường dẫn tuyệt đối. Mỗi lượt dở dang chạy lại từ đầu. Chỉ dùng ZIP của chính lần thử này.""", "markdown")
cell("""STAGE = "smoke"
LIMIT = 0  # 0 chạy hết giai đoạn
RESUME = ""  # ZIP kết quả v23c_lead.zip của phiên trước
DEV_ROOT = ""  # thư mục chứa configs và experiments của split v2
V20_RECEIPTS = ""  # tùy chọn, mảng JSON 20 biên nhận nền T6
""")
cell("""import base64, hashlib, json, os, shutil, subprocess, zipfile, zlib
from pathlib import Path
blob = base64.b64decode('""" + b64encode(payload).decode() + """')
version = hashlib.sha256(blob).hexdigest()
assert version == '""" + sha256(payload).hexdigest() + """'
root = Path('/kaggle/temp') / ('v23c_lead_' + version[:12])
root.mkdir(parents=True, exist_ok=True)
os.chdir(root)
for name, data in json.loads(zlib.decompress(blob)).items():
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(data, encoding='utf8', newline='\\n')
out = root / 'v23c_lead'
out.mkdir(exist_ok=True)
if RESUME and not (out / 'version.txt').exists():
    with zipfile.ZipFile(RESUME) as archive:
        if archive.read('version.txt').decode() != version:
            raise ValueError('Checkpoint khác phiên bản mã')
        archive.extractall(out)
(out / 'version.txt').write_text(version)
print('Đã giải nén và xác thực mã', version)
""")
cell("""os.chdir(root)
exec(Path('research/energy/v23c_lead/setup_cpu.py').read_text(encoding='utf8'))
subprocess.run([python, '-m', 'unittest', 'research.energy.v23c_lead.test_v23c_lead'], env=env, check=True)
""")
cell("""## Đo theo cặp
Điểm thấp hơn tốt hơn. Δ âm có lợi. Xem từng CSV để đối chiếu thời điểm lệnh, preflush và mức phạt. Cột 06–10h chỉ dùng chẩn đoán. File JSON tổng hợp gồm chênh lệch cả lượt, trường hợp xấu nhất, bỏ tòa tốt nhất và khoảng bootstrap khi đủ tòa. Trọng số T6 tính lại theo v23c nếu thiếu biên nhận v20.""", "markdown")
cell("""args = json.dumps([STAGE, LIMIT, DEV_ROOT, V20_RECEIPTS])
dest = Path('/kaggle/working/v23c_lead.zip')
env['V23C_LEAD_ZIP'] = str(dest)
try:
    subprocess.run([python, '-u', '-m', 'research.energy.v23c_lead.benchmark', args],
                   env=env, cwd=root, check=True)
finally:
    if out.with_suffix('.zip').exists():
        shutil.copyfile(out.with_suffix('.zip'), dest)
        print('Đã lưu ZIP', dest)
""")
cell("""from IPython.display import FileLink, display
os.chdir(dest.parent)
display(FileLink(dest.name))
summary = out / (STAGE + '.json')
if summary.exists():
    for mode, stats in json.loads(summary.read_text()).items():
        print('Kết quả', mode, json.dumps({k:v for k,v in stats.items() if k != 'pairs'},
                                           indent=2, ensure_ascii=False))
else:
    print('Chưa đủ lượt, tiếp tục cùng giai đoạn.')
""")
book = dict(nbformat=4, nbformat_minor=5, cells=cells,
            metadata=dict(kernelspec=dict(name="python3", language="python", display_name="Python 3")))
target = ROOT / "notebooks/v23c_lead.ipynb"
target.parent.mkdir(exist_ok=True)
target.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
print("Đã đóng gói", target)
