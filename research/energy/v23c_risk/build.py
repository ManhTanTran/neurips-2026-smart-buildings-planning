"""Đóng gói từ thư mục gốc bằng python -m research.energy.v23c_risk.build."""
import ast
import base64
from hashlib import sha256
import json
from pathlib import Path
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def read(path):
    return path.read_text(encoding="utf8")


def portable():
    # Chỉ lấy các hàm thuần của T6. Runner gốc nhập msvcrt trên Windows.
    text = "from hashlib import file_digest, sha256\nimport json\nimport yaml\n\n"
    for file, names in [
        ("energy/generate_t6.py", "TRAIN_SCALE WINTER_STRIPS ARTIFACTS file_sha read_yaml write_json scenario_hashes verify_scenario"),
        ("energy/tune_v16.py", "PARTS CLIMATE_COUNTS WINTER_SHARE COMFORT_LIMIT winter_case training_set winter_weights score"),
        ("occupancy/validate_recovery.py", "DEV_EXTRA"),
    ]:
        src = read(ROOT / "research" / file)
        required = set(names.split())
        for node in ast.parse(src).body:
            name = node.name if isinstance(node, ast.FunctionDef) else (
                getattr(node.targets[0], "id", "") if isinstance(node, ast.Assign) else "")
            if name in required:
                text += ast.get_source_segment(src, node) + "\n\n"
                required.remove(name)
        assert not required, required
    return text


def bundle():
    files = {}
    for path in ["hvac/__init__.py", "hvac/common/__init__.py", "hvac/policies/v0_baseline/LICENSE",
                 "hvac/policies/v0_baseline/SOURCE.md"]:
        files[path] = read(ROOT / path)
    for folder in ("v1_modular", "v2_hot_guard", "v3_cma", "v6_preflush", "v20_t6_base"):
        for path in (ROOT / "hvac/policies" / folder).glob("*.py"):
            files[path.relative_to(ROOT).as_posix()] = read(path)
    for path in HERE.glob("*.py"):
        if path.name != "build.py":
            files["v23c_risk/" + path.name] = read(path)
    files["v23c_risk/t6.py"] = portable()
    files["v23c_risk/t6_synthetic_manifest.json"] = read(ROOT / "reports/tracks/t6_synthetic_manifest.json")
    for path, src in files.items():
        if path.endswith(".py"):
            compile(src, path, "exec")
    return json.dumps(files, sort_keys=True, ensure_ascii=False).encode()


CONFIG = """# Chọn smoke, screen, confirm hoặc dev_14. Mỗi lượt hoàn tất đủ số bước.
STAGE = "smoke"
LIMIT = 0  # Số lượt mới tối đa trong lô. 0 để chạy hết.
RESUME = ""  # Đường dẫn ZIP v23c_risk từ phiên trước
DEV_ROOT = ""  # Thư mục chứa configs và experiments của split v2 nếu chạy dev_14
T6_ROOT = ""  # Thư mục fit chứa candidates, train/base và train/g01-02 nếu có
RECEIPT = ""  # Tệp candidates/g01-02.json nếu có
"""

UNPACK = """import os, sys, subprocess, shutil, base64, zlib, json, hashlib, zipfile
from pathlib import Path
WORK = Path.cwd().resolve()
raw = zlib.decompress(base64.b64decode('@DATA@'))
token = hashlib.sha256(raw).hexdigest()
assert token == '@TOKEN@'
code = WORK / ('v23c_risk_src_' + token[:12])
for name, text in json.loads(raw).items():
    path = code / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf8')
manifest = json.loads((code / 'v23c_risk/t6_synthetic_manifest.json').read_text(encoding='utf8'))
env = dict(os.environ, V23C_T6=T6_ROOT, PYTHONPATH=str(code), OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
           MKL_NUM_THREADS='1', WRAPT_DISABLE_EXTENSIONS='true', PYTHONUTF8='1')
print('Đã kiểm tra gói mã', token)
"""

INSTALL = """kit = Path('/kaggle/temp/v23c_risk_starter')
kit.parent.mkdir(exist_ok=True)
if not kit.exists():
    subprocess.run(['git','clone','--quiet','https://github.com/smart-buildings-2026/starter-kit.git',str(kit)],check=True)
commit = manifest['starter_commit']
subprocess.run(['git','checkout','--detach',commit], cwd=kit, check=True)
assert subprocess.check_output(['git','rev-parse','HEAD'], cwd=kit, text=True).strip() == commit
if not shutil.which('uv'):
    subprocess.run([sys.executable,'-m','pip','install','-q','uv'],check=True)
subprocess.run(['uv','sync','--frozen','--python','3.12.13','--no-dev','--no-install-project'],cwd=kit,check=True)
python = str(kit / '.venv/bin/python')
env['PYTHONPATH'] = os.pathsep.join([str(code), str(kit)])
subprocess.run([python,'-c','from smart_buildings import evaluate; import v23c_risk.benchmark'], env=env,check=True)
"""

CHECK = """subprocess.run([python,'-m','unittest','v23c_risk.test_v23c_risk'],env=env,check=True)
if RECEIPT:
    spec = json.loads(Path(RECEIPT).read_text(encoding='utf8'))
    subprocess.run([python,'-c','from v23c_risk.policy import PARAMS; import json,sys; assert json.loads(sys.argv[1]) == dict(base="hvac:v20",params=PARAMS)',json.dumps(spec)],env=env,check=True)
    print('Khớp biên nhận T6')
else:
    print('Chưa gắn biên nhận g01-02')
"""

RUN = """out = WORK / 'v23c_risk'
if RESUME and not (out / 'plan.json').exists():
    with zipfile.ZipFile(RESUME) as archive:
        assert json.loads(archive.read('plan.json'))['token'] == token
        archive.extractall(out)
if STAGE == 'dev_14' and not DEV_ROOT:
    raise ValueError('Cần dữ liệu split v2 để xác nhận dev_14')
out.mkdir(exist_ok=True)
try:
    with (out / 'v23c_risk.log').open('a', encoding='utf8') as log:
        cmd = [python,'-u','-m','v23c_risk.benchmark',STAGE,str(LIMIT),str(out),str(kit),
               str(Path(DEV_ROOT).resolve()),token]
        with subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) as proc:
            for line in proc.stdout:
                log.write(line)
                log.flush()
                print(line,end='')
            if proc.wait():
                raise RuntimeError('Lượt chấm lỗi, xem nhật ký v23c_risk.log')
finally:
    archive = shutil.make_archive(str(out),'zip',out)
    print('Tệp kết quả',archive)
from IPython.display import FileLink, display
display(FileLink('v23c_risk.zip'))
"""


def build():
    raw = bundle()
    unpack = UNPACK.replace("@DATA@", base64.b64encode(zlib.compress(raw, 9)).decode()).replace(
        "@TOKEN@", sha256(raw).hexdigest())
    cells = []
    for src in [
        "## v23c_risk · Dự báo quá nóng theo lịch\nKaggle CPU, bật Internet để tải starter kit và uv. "
        "Chạy smoke một cặp đủ tuần, sau đó screen → confirm → dev_14. Giữ ZIP của từng lô. "
        "Trong phiên mới gắn ZIP và đặt RESUME. Trong cùng phiên dùng lại thư mục hiện hành.",
        CONFIG, "## Giải nén mã nguồn và kiểm tra SHA-256", unpack,
        "## Cài Python và thư viện theo uv.lock của starter kit", INSTALL,
        "## Kiểm thử dữ liệu giả và đối chiếu tham số", CHECK,
        "## Chấm nền trước rồi mới can thiệp\nĐọc detector.csv theo tòa và seed. "
        "Cột pr_auc dùng average precision. Giá trị trống là không xác định. "
        "Chỉ diễn giải JSON khi complete bằng true. Điểm thấp hơn tốt hơn. "
        "Không suy ra số người từng phòng từ tổng của tòa.", RUN]:
        md = src.startswith("##")
        if not md:
            compile(src, "cell", "exec")
        cells.append(dict(cell_type="markdown" if md else "code", metadata={}, id=f"risk-{len(cells)}",
                          source=src.splitlines(True), **({} if md else dict(outputs=[], execution_count=None))))
    out = ROOT / "notebooks/v23c_risk.ipynb"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(dict(nbformat=4, nbformat_minor=5, cells=cells,
                                   metadata=dict(kernelspec=dict(name="python3", language="python",
                                                                 display_name="Python 3"))),
                              ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    build()
