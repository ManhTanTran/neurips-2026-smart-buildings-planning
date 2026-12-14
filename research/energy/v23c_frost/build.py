"""Đóng gói mã trong worktree, không cần checkout dự án trên Kaggle."""
import ast
import base64
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

import nbformat as nb

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def extract(file, names):
    source = (ROOT / ("research/" + file + ".py")).read_text("utf8")
    parts = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef):
            name = node.name
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
        else:
            continue
        if name in names.split():
            parts[name] = ast.get_source_segment(source, node)
    assert set(parts) == set(names.split())
    return "\n\n".join(parts.values())


def payload():
    project = """import hashlib, random, json, os
from contextlib import chdir
from hashlib import sha256, file_digest
from pathlib import Path
from time import perf_counter
import numpy as np
import yaml

STARTER = Path(os.environ['FROST_STARTER'])
"""
    project += "\n\n".join([
        extract("energy/generate_t6", "SEEDS TRAIN_SCALE WINTER_STRIPS ARTIFACTS file_sha write_json read_yaml scenario_hashes verify_scenario"),
        extract("energy/tune_v16", "CLIMATE_COUNTS WINTER_SHARE winter_case training_set winter_weights"),
        extract("energy/breakdown", "run").replace("policy_type=ColdTankPolicy", "policy_type"),
    ])
    files = {"project.py": project}
    for folder in ["common", *["policies/" + f for f in
                              ("v1_modular", "v2_hot_guard", "v3_cma", "v6_preflush", "v20_t6_base")]]:
        for path in (ROOT / "hvac" / folder).glob("*.py"):
            files[path.relative_to(ROOT).as_posix()] = path.read_text("utf8")
    for name in ("hvac/__init__.py", "hvac/policies/v0_baseline/LICENSE", "hvac/policies/v0_baseline/SOURCE.md"):
        files[name] = (ROOT / name).read_text("utf8")
    for path in HERE.glob("*.py"):
        if path.name in {"benchmark.py", "scenarios.py", "metrics.py", "policy.py", "test_frost.py"}:
            files[path.name] = path.read_text("utf8")
    manifest = (ROOT / "reports/tracks/t6_synthetic_manifest.json").read_text("utf8")
    receipt = json.loads((ROOT / "reports/tracks/t6.json").read_text("utf8"))
    assert sha256(manifest.encode()).hexdigest() == receipt["results_from"]["synthetic_sha256"]
    assert receipt["kaggle"]["candidate"] == "g01-02"
    files["manifest.json"] = manifest
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for name, data in sorted(files.items()):
            if name.endswith(".py"):
                compile(data, name, "exec")
            z.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
    return stream.getvalue()


CONFIG = """# Đổi chế độ theo thứ tự smoke → screen → confirm.
STAGE = "confirm"
BUDGET = 0  # Số lượt mới tối đa mỗi lô. 0 chạy hết.
RESUME = ""  # Tệp v23c_frost.zip đã gắn từ phiên Kaggle trước.
WORK = "/kaggle/working"
"""

INIT = """from pathlib import Path
import subprocess, sys, shutil, os, json, io, base64, zipfile, hashlib
os.environ["MPLBACKEND"] = "Agg"
os.environ["PYTHONUNBUFFERED"] = "1"
work = Path(WORK).resolve()
out = work / "v23c_frost"
scratch = Path("/kaggle/temp") if work == Path("/kaggle/working") else work
scratch.mkdir(parents=True, exist_ok=True)
code = scratch / "v23c_frost_src"
starter = scratch / "v23c_frost_starter"
version = hashlib.sha256(bundle).hexdigest()
assert version == EXPECTED
with zipfile.ZipFile(io.BytesIO(bundle)) as z:
    z.extractall(code)
commit = json.loads((code / "manifest.json").read_text("utf8"))["starter_commit"]
env = dict(os.environ, FROST_OUT=str(out), FROST_VERSION=version, FROST_STARTER=str(starter),
           PYTHONPATH=os.pathsep.join(map(str, (code, starter))),
           OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
           CUDA_VISIBLE_DEVICES="", PYTHONUTF8="1")
def run(*args):
    subprocess.run(list(map(str, args)), cwd=work, env=env, check=True)
run(sys.executable, "-c", "import benchmark, os; assert str(benchmark.OUT) == os.environ['FROST_OUT']; print('Đã kiểm tra mã và 10 ca T6')")
run(sys.executable, "-m", "unittest", "test_frost")
"""

SETUP = """# Kaggle CPU có Internet. Dùng đúng commit và uv.lock của dự án.
if not starter.exists():
    run("git", "clone", "--no-checkout", "https://github.com/smart-buildings-2026/starter-kit.git", starter)
    run("git", "-C", starter, "checkout", "--detach", commit)
assert subprocess.check_output(["git", "-C", starter, "rev-parse", "HEAD"], text=True).strip() == commit
run(sys.executable, "-m", "pip", "install", "-q", "uv==0.11.0")
env["UV_PROJECT_ENVIRONMENT"] = str(scratch / "v23c_frost_env")
run(sys.executable, "-m", "uv", "sync", "--project", starter, "--python", "3.12.13",
    "--frozen", "--no-install-project")
python = Path(env["UV_PROJECT_ENVIRONMENT"]) / "bin/python"
run(python, "-c", "import benchmark, smart_buildings.evaluate; print('Đã nạp bộ chấm điểm')")
"""

EXECUTE = """if RESUME:
    with zipfile.ZipFile(RESUME) as z:
        for name in z.namelist():
            if Path(name).name != name or not name.endswith((".json", ".csv", ".csv.gz")):
                raise ValueError("Tệp lạ trong ZIP")
            if not (out / name).exists():
                z.extract(name, out)
out.mkdir(exist_ok=True)
try:
    run(python, code / "benchmark.py", STAGE, BUDGET)
finally:
    archive = shutil.make_archive(str(out), "zip", out)
    print("Đã lưu kết quả và checkpoint tại", archive)
import csv
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    receipt = json.loads(z.read("summary.json"))
    assert receipt["version"] == version
    if not BUDGET or receipt["complete"]:
        assert receipt["complete"]
        rows = list(csv.DictReader(io.StringIO(z.read("cases.csv").decode())))
        assert len(rows) == {"smoke": 3, "screen": 12, "confirm": 44}[STAGE]
        assert len(z.read("periods.csv")) > 0
        for r in rows:
            tag = "_".join([r["suite"], r["arm"], r["case"].replace("/", "_"), r["seed"], r["steps"]])
            for suffix, key in ((".csv.gz", "log_sha"), (".periods.json", "periods_sha")):
                assert hashlib.sha256(z.read(tag + suffix)).hexdigest() == r[key]
            assert json.loads(z.read(tag + ".json"))["log_sha"] == r["log_sha"]
        print("Đã kiểm tra ZIP và mã băm của", len(rows), "lượt")
"""

if __name__ == "__main__":
    data = payload()
    source = f"EXPECTED = '{sha256(data).hexdigest()}'\nbundle = __import__('base64').b64decode('{base64.b64encode(data).decode()}')\n"
    md, cell = nb.v4.new_markdown_cell, nb.v4.new_code_cell
    book = nb.v4.new_notebook(cells=[
        md("""# v23c_frost · Sưởi ban đêm khi không người
Kaggle CPU riêng tư, bật Internet. Mã và manifest đã nhúng, tải starter đúng commit. Không nộp bài.
**confirm** chạy sàng ba cấu hình trên bốn ca rồi hoàn tất 20 cặp v23c và 5°C. **screen** chỉ sàng. **smoke** chạy riêng 96 bước.
Đặt BUDGET để chia lô theo lượt nguyên vẹn. Gắn ZIP cũ rồi điền RESUME khi đổi phiên. Giữ cùng phiên bản mã. Nếu lỗi giữa lượt, chạy lại lượt đó."""),
        cell(CONFIG), cell(source + INIT), cell(SETUP), cell(EXECUTE),
        md("""## Đọc kết quả
Tải v23c_frost.zip trong Output. Kiểm tra complete và stage trước khi diễn giải summary.json. Điểm thấp hơn tốt hơn. unused loại bốn lượt sàng. Xem cases.csv, periods.csv và từng CSV nén. T6 là train, không ngoại suy public."""),
        cell("""from IPython.display import FileLink, display
display(FileLink("v23c_frost.zip"))
if (out / "summary.json").exists():
    result = json.loads((out / "summary.json").read_text("utf8"))
    print("Chế độ", result["stage"], "đã đủ lượt", result["complete"])
    for label in ("smoke", "screen", "confirm", "unused"):
        for arm, row in result.get(label, {}).items():
            print(label, arm, "Δ", row["delta"]["score"], "phần trăm", row["pct"],
                  "số lượt thắng", row["wins"], "khoảng 95%", row.get("bootstrap95"))""")
    ], metadata={"kernelspec": dict(name="python3", display_name="Python 3", language="python")})
    for i, c in enumerate(book.cells):
        c.id = f"frost-{i}"
        if c.cell_type == "code":
            compile(c.source, c.id, "exec")
    nb.validate(book)
    output = ROOT / "notebooks/v23c_frost.ipynb"
    output.parent.mkdir(exist_ok=True)
    output.write_text(nb.writes(book) + "\n", encoding="utf8", newline="\n")
    print("Đã tạo", output)
