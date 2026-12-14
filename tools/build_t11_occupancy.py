"""Đóng gói notebook T11 độc lập. Chỉ đọc mã và dữ liệu, không chạy simulator."""
import argparse
import base64
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
import re
import subprocess
import tarfile
from zipfile import ZipFile, ZipInfo

import yaml

from hvac.registry import ROOT
from research.t11_occupancy.experiment import BUILDINGS, PREFIX, SEED, STEPS
from research.t11_occupancy.session import MANIFEST

T6 = "cf915026bc3fc35568776eeb048593dc56d73d80"
T9 = "15e4c62f5ea5e328a8a2105f254e75e96db70c18"
STARTER_SHA = "1fb75606d12e016463fbc63de704967c5b2bf9d5"


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def check(data, expected, name):
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Không khớp manifest T6 ở {name}.")


def scenario(folder, record):
    case = record["case"]
    directory = folder / "scenarios" / case
    root = "smart_buildings/training_scenarios"
    files = {}
    building = folder / "buildings" / (case.split("/")[0] + ".yaml")
    check(building.read_bytes(), record["building_sha256"], building)
    for name, expected in record["hashes"].items():
        file = directory / name
        raw = data = file.read_bytes()
        if name == "config.yaml":
            config = yaml.safe_load(raw)
            del config["output_base_dir"]
            raw = json.dumps(config, sort_keys=True, default=str).encode()
            config["output_base_dir"] = root
            data = yaml.safe_dump(config).encode()
        elif name == "config.gin":
            gin = portable = file.read_text(encoding="utf8")
            for key, leaf in (("floor_plan_filepath", "floor_plan.npy"), ("zone_map_filepath", "zone_map.npy"),
                              ("metrics_path", "metrics")):
                pattern = rf'^{key} = "[^"]+/{leaf}"$'
                gin, count = re.subn(pattern, f"{key} = '{leaf}'", gin, flags=re.M)
                if count != 1:
                    raise ValueError(f"Sai đường dẫn {key} tại {case}.")
                portable = re.sub(pattern, f'{key} = "{root}/{case}/{leaf}"', portable, flags=re.M)
            raw = gin.encode()
            binding = "randomized_occupancy/RandomizedArrivalDepartureOccupancy:"
            if portable.count(binding) != 1:
                raise ValueError(f"Không xác định được cấu hình người ở {case}.")
            data = portable.replace(binding, binding + f"\n  seed = {SEED}").encode()
        check(raw, expected, file)
        files[f"starter-kit/{root}/{case}/{name}"] = data
    return files


def collect(starter, synthetic):
    source = json.loads(git(ROOT, "show", T6 + ":reports/tracks/t6_synthetic_manifest.json"))
    if source["starter_commit"] != STARTER_SHA:
        raise ValueError("Phiên bản starter kit không khớp T6.")
    mapping = {r["seed"]: r for r in source["synthetic"]}
    records = [mapping[i] for i in BUILDINGS]
    listing = git(starter, "ls-tree", "-r", "--name-only", STARTER_SHA, "smart_buildings").decode().splitlines()
    paths = {s for s in listing if s.endswith((".py", ".proto")) and not s.endswith("_test.py")
             and "/eval_suite/" not in s and "/training_scenarios/" not in s}
    paths.update(("LICENSE", "NOTICE", "pyproject.toml"))
    paths.update("smart_buildings/weather/csv/" + r["climate"] + ".csv" for r in records)
    archive = git(starter, "archive", "--format=tar", STARTER_SHA, "--", *sorted(paths))
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        files = {"starter-kit/" + f.name: tree.extractfile(f).read() for f in tree if f.isfile()}
    if len(files) != len(paths):
        raise ValueError("Thiếu tệp trong starter kit.")
    for r in records:
        name = "weather/csv/" + r["climate"] + ".csv"
        check(files["starter-kit/smart_buildings/" + name], source["weather_inputs"][name], name)
        files.update(scenario(synthetic, r))
    # Bản logger của T6 nhận lớp policy trực tiếp, không cần phụ thuộc ColdTank.
    files["research/energy/breakdown.py"] = git(ROOT, "show", T6 + ":research/energy/breakdown.py")
    local = [ROOT / "hvac/__init__.py", ROOT / "hvac/policies/v0_baseline/LICENSE",
             ROOT / "hvac/policies/v0_baseline/SOURCE.md"]
    for folder in ("hvac/common", "hvac/policies/v1_modular", "hvac/policies/v2_hot_guard",
                   "hvac/policies/v3_cma", "hvac/policies/v6_preflush",
                   "hvac/policies/t11_occupancy", "research/t11_occupancy"):
        local.extend((ROOT / folder).glob("*.py"))
    for file in local:
        files[file.relative_to(ROOT).as_posix()] = file.read_text(encoding="utf8").encode()
    for name, raw in files.items():
        if name.endswith((".gin", ".yaml", ".py")) and re.search(rb"[A-Za-z]:[/\\]Users[/\\]", raw, re.I):
            raise ValueError(f"Còn đường dẫn máy cá nhân trong {name}.")
        if name.endswith(".py"):
            compile(raw, name, "exec")
    manifest = dict(starter_commit=STARTER_SHA, t6_commit=T6, seed=SEED, steps=STEPS,
                    cases=[r["case"] for r in records],
                    files={n: sha256(v).hexdigest() for n, v in files.items()})
    files[MANIFEST] = json.dumps(manifest, sort_keys=True, indent=2).encode()
    return files


def pack(files):
    data = io.BytesIO()
    with ZipFile(data, "w") as z:
        for name, raw in sorted(files.items()):
            z.writestr(ZipInfo(name), raw)
    return lzma.compress(data.getvalue(), preset=6)


INTRO = """# T11 · Nhận diện phòng trống và giảm tải lạnh buổi chiều

**Chạy trên Kaggle CPU** · Bật Internet rồi chọn **Save & Run All**. Mã và tám ca đã nằm trong notebook. Internet chỉ dùng để cài thư viện. Chạy lần đầu không cần gắn Dataset. Đây là phép đo A/B, không gửi bài lên bảng xếp hạng.

- **A** dùng v6 Rule. **B** giữ bổ sung tín hiệu một người rời phòng khi v6 bỏ qua cả lượt. Chỉ nới biên nóng thêm 0,5 K ở phòng mới xác định trống, còn ít nhất 5 người quan sát được trong tòa, gió lạnh trên mức sàn và van sưởi đóng.
- Tám tòa tổng hợp T6, hai tòa mỗi khí hậu, seed người 74111. Mỗi nhánh chạy 1.728 bước từ 06h Chủ nhật đến 06h thứ Bảy. T11 chỉ can thiệp từ 13h đến trước 19h thứ Hai–thứ Năm. Theo dõi thêm đến hết thứ Sáu và sáng thứ Bảy để tính chi phí hồi phục.
- Mỗi cặp phải khớp trạng thái quan sát đầu, số người từng phòng và các lệnh cùng điểm trước lần nới đầu tiên. Trên mỗi ca A, kiểm tra riêng 576 lệnh với T11 tắt.
- Điểm thấp hơn tốt hơn. So **B trừ A** trên toàn kỳ. Đạt sàng lọc nếu điểm giảm, năng lượng cộng carbon giảm, phần tăng phạt tiện nghi không vượt 25% số điểm tiết kiệm và không khí hậu nào tăng quá 0,5%. Điểm ở đây chỉ có ý nghĩa trong bộ thử này.

Tải các tệp bắt đầu bằng **t11_occupancy_** ở Output. Nếu phiên dừng sớm, gắn checkpoint ZIP gần nhất dưới dạng Dataset riêng tư rồi chạy lại. Giảm WORKERS xuống 1 khi thiếu RAM.

Dùng Heat-Balance Dispatch của nmindui và starter-kit 1fb7560. Gói kèm giấy phép và thông tin nguồn. Dữ liệu nhãn theo phòng chỉ dùng để đánh giá sau lệnh."""


SETUP = '''from pathlib import Path
from hashlib import sha256
import base64
import io
import json
import lzma
import os
import shutil
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

WORKERS = 2
deadline = time.time() + 8 * 3600 - 300
inputs = Path("/kaggle/input")
output = Path("/kaggle/working")
if sys.platform != "linux" or not output.is_dir():
    raise RuntimeError("Hãy mở notebook trong Kaggle để chạy.")
workspace = Path(tempfile.mkdtemp(prefix="t11-occ-"))
'''


def embedded(bundle):
    encoded = base64.b64encode(bundle).decode()
    chunks = "\n".join(encoded[i:i+2048] for i in range(0, len(encoded), 2048))
    return f'''# Dữ liệu, starter kit và mã đã nén. Không cần sửa ô này.
expected = "{sha256(bundle).hexdigest()}"
blob = base64.b64decode("""
{chunks}
""")
if sha256(blob).hexdigest() != expected:
    raise ValueError("Gói nhúng bị thay đổi. Hãy nhập lại notebook gốc.")
with ZipFile(io.BytesIO(lzma.decompress(blob))) as archive:
    header = "{MANIFEST}"
    raw = archive.read(header)
    manifest = json.loads(raw)
    (workspace / header).write_bytes(raw)
    for name, digest in manifest["files"].items():
        dest = (workspace / name).resolve()
        if not dest.is_relative_to(workspace):
            raise ValueError("Đường dẫn không hợp lệ.")
        data = archive.read(name)
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Sai SHA-256 tại {{name}}.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
del blob
print("Đã xác minh gói T11", expected)
print("Các ca đã khóa", *manifest["cases"], sep="\\n")
'''


RUN = '''candidates = list(inputs.rglob("t11_occupancy_checkpoint.zip"))
if not candidates:
    candidates = [f.parent for f in inputs.rglob("t11_occupancy_checkpoint.json")]
if len(candidates) > 1:
    raise ValueError("Chỉ gắn một checkpoint T11 phòng trống.")
env.pop("T11_OCC_RESUME", None)
if candidates:
    env["T11_OCC_RESUME"] = str(candidates[0])
    print("Tiếp tục từ", candidates[0])
env["T11_OCC_WORKERS"] = str(WORKERS)
env["T11_OCC_DEADLINE"] = str(deadline)
command = [python, "-X", "utf8", "-B", "-u", "-m", "research.t11_occupancy.session"]
subprocess.run(command, cwd=workspace, env=env, check=True)
'''


VIEW = '''import pandas as pd
from IPython.display import display

result = json.loads((output / "t11_occupancy_result.json").read_text())
print(f"Đã ghép {result['pairs']}/{len(result['cases'])} cặp.")
if not result["complete"]:
    print("Chưa đủ dữ liệu kết luận. Hãy gắn checkpoint mới nhất và chạy tiếp.")
elif result["pass_screen"]:
    print("Đạt điều kiện sàng lọc trên bộ thử T11.")
else:
    print("Chưa đạt điều kiện sàng lọc trên bộ thử T11.")
if result["pairs"]:
    cases = pd.read_csv(output / "t11_occupancy_cases.csv")
    phases = pd.read_csv(output / "t11_occupancy_phases.csv")
    print(f"Điểm trung bình A {result['A_score']:.8f} · B {result['B_score']:.8f} · thay đổi {result['change_pct']:+.3f}%")
    print(f"Nới {result['relaxed_zone_steps']} lượt phòng, trong đó {result['relaxed_errors']} lượt còn người.")
    if result["residual_cases"]:
        print("Cần kiểm tra hồi phục thêm. Các ca còn lệch nhiệt phòng hoặc bồn trên 0,1 K lúc 06h thứ Bảy", *result["residual_cases"])
    share = result["comfort_share_pct"]
    print(f"Phạt tiện nghi tăng so với tiết kiệm {share:+.2f}%" if share is not None else "Không tiết kiệm được năng lượng cộng carbon.")
    print("Mức đổi điểm theo khí hậu", {k: round(v, 4) for k, v in result["climate_change_pct"].items()}, "(%)")
    cols = ["case", "A_score", "B_score", "delta_pct", "changed_steps", "B_relaxed", "B_relaxed_errors"]
    display(cases[cols].rename(columns=dict(zip(cols, ["Ca", "A · v6", "B · T11", "Đổi điểm (%)", "Bước đổi lệnh", "Lượt nới", "Nới nhầm"]))).round(7))
    labels = dict(warmup="Trước can thiệp", afternoon="13h–19h", night="19h–02h30",
                  morning="02h30–13h hôm sau", tail="Sau 13h thứ Sáu")
    effects = phases.groupby("phase", sort=False)[["delta_score_sum", "delta_cooling_kwh", "delta_gas_kwh"]].sum()
    effects.index = effects.index.map(labels)
    effects.index.name = "Giai đoạn"
    effects.columns = ["Tổng chênh điểm", "Điện lạnh (kWh)", "Gas (kWh)"]
    display(effects.round(6))
print("Tệp kết quả", *[f.name for f in sorted(output.glob("t11_occupancy_*"))], sep="\\n")
'''


def build(starter, synthetic):
    files = collect(starter, synthetic)
    payload = pack(files)
    # Dùng lại cách cài thư viện đã chạy thành công trên Kaggle CPU của T9.
    old = json.loads(git(ROOT, "show", T9 + ":notebooks/t9_k1.ipynb"))
    install = "".join(old["cells"][2]["source"]).split("checkpoint = locate(")[0]
    install = install.replace(', T9_DEADLINE=str(deadline)', '').replace('"install", "--target"', '"install", "-q", "--target"')
    if not install.startswith("python =") or "env = dict" not in install:
        raise ValueError("Không nhận diện được ô cài đặt T9.")
    sections = [("intro", INTRO), ("setup", SETUP), ("bundle", embedded(payload)),
                ("install", 'print("Đang cài thư viện cho môi trường riêng của T11…")\n' + install),
                ("run", RUN), ("report", VIEW)]
    cells = []
    for name, source in sections:
        kind = "markdown" if name == "intro" else "code"
        cell = dict(cell_type=kind, id="occ-" + name, source=source.splitlines(True), metadata={})
        if kind == "code":
            compile(source, "<ô " + name + ">", "exec")
            cell.update(execution_count=None, outputs=[])
        if name == "bundle":
            cell["metadata"] = {"jupyter": {"source_hidden": True}, "collapsed": True}
        cells.append(cell)
    book = dict(nbformat=4, nbformat_minor=5, cells=cells, metadata=old["metadata"])
    file = ROOT / "experiments/t11" / (PREFIX + "_kaggle.ipynb")
    file.parent.mkdir(exist_ok=True)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    print(f"Đã tạo {file} với {len(files)} tệp nhúng, {file.stat().st_size:,} byte.")
    print("SHA-256 notebook", sha256(file.read_bytes()).hexdigest())
    print("SHA-256 manifest", sha256(files[MANIFEST]).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, default=ROOT / "starter-kit")
    parser.add_argument("--synthetic", type=Path, default=ROOT / "experiments/synthetic/t6")
    args = parser.parse_args()
    build(args.starter, args.synthetic)
