"""Đóng gói K1 từ manifest T6. Chỉ đọc file, không khởi tạo môi trường."""
import argparse
import ast
import csv
from datetime import datetime, timezone
from functools import lru_cache
import io
import json
from pathlib import Path
import subprocess
import tarfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import yaml

from hvac.policies.v24_regime_tuned.policy import V6Policy, weather_step
from research.t10.search import BOUNDS, TRAIN
from research.t10.storage import digest

ROOT = Path(__file__).resolve().parents[1]
T6 = "cf91502"
HOLD = {"warm": (1000, 1019, 1001, 1020, 1004, 1017, 1011, 1026), "cold": (1002, 1003, 1009)}
MANIFEST = "t10_manifest.json"


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def from_t6(name):
    return git(ROOT, "show", f"{T6}:{name}")


def checked(data, expected, name):
    if digest(data) != expected:
        raise ValueError(f"SHA-256 khác manifest T6: {name}")
    return data


def scenario(synthetic, row):
    case = row["case"]
    folder = synthetic / "scenarios" / case
    building = synthetic / "buildings" / (case.split("/")[0] + ".yaml")
    checked(building.read_bytes(), row["building_sha256"], building)
    files = {}
    for name, expected in row["hashes"].items():
        path = folder / name
        data = original = path.read_bytes()
        if name == "config.yaml":
            config = yaml.safe_load(data)
            del config["output_base_dir"]
            original = json.dumps(config, sort_keys=True, default=str).encode()
            config["output_base_dir"] = "@T10_SCENARIO@"
            data = yaml.safe_dump(config).encode()
        elif name == "config.gin":
            gin = path.read_text(encoding="utf-8")
            normalized = portable = gin
            for key, file in (("floor_plan_filepath", "floor_plan.npy"), ("zone_map_filepath", "zone_map.npy"),
                              ("metrics_path", "metrics")):
                line = f'{key} = "{(folder / file).as_posix()}"'
                if line not in gin.splitlines():
                    raise ValueError(f"Sai đường dẫn {key} ở {case}")
                normalized = normalized.replace(line, f"{key} = '{file}'")
                portable = portable.replace(line, f'{key} = "@T10_SCENARIO@/{file}"')
            data, original = portable.encode(), normalized.encode()
        checked(original, expected, path)
        files[f"scenarios/{case}/{name}"] = data
    return files


@lru_cache
def weather(path, expected):
    raw = checked(path.read_bytes(), expected, path)
    points = list(csv.DictReader(io.StringIO(raw.decode())))
    times = [datetime.strptime(r["Time"], "%Y%m%d-%H%M").replace(tzinfo=timezone.utc).timestamp() for r in points]
    return times, [(float(r["TempF"]) - 32) * 5 / 9 + 273.15 for r in points]


def cold_steps(row, starter, manifest):
    name = f"weather/csv/{row['climate']}.csv"
    times, temps = weather(starter / "smart_buildings" / name, manifest["weather_inputs"][name])
    start = datetime.fromisoformat(row["start"]).replace(tzinfo=timezone.utc).timestamp()
    stamps = start + 300 * np.arange(2016)
    if stamps[0] < times[0] or stamps[-1] > times[-1]:
        raise ValueError(f"Ngoài dải thời tiết: {row['case']}")
    ema, regime, cold = None, "warm", 0
    for kelvin in np.interp(stamps, times, temps):
        ema, regime = weather_step(ema, regime, kelvin)
        cold += regime == "cold"
    return cold


def notebooks(bundle_sha, manifest_sha):
    old = json.loads(from_t6("notebooks/t6_v20_kaggle.ipynb"))
    install = "".join(old["cells"][2]["source"]).split('preflight = """')[0]
    install = install.replace('"seaborn==0.13.2",', '"seaborn==0.13.2", "psutil==6.1.1", "cma==4.6.0",')
    install = install.replace('MKL_NUM_THREADS="1"', 'MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1", PYTHONHASHSEED="0"')
    setup = "".join(old["cells"][1]["source"])
    helpers = setup[setup.index("def digest"):setup.index("manifest = prepare_input()")]
    helpers = helpers.replace("t6_v20_input", "t10_input").replace("@T6_SCENARIO@", "@T10_SCENARIO@").replace("ZIP T6", "ZIP T10")
    for group, label in (("warm", "ấm"), ("cold", "lạnh")):
        intro = f"""# T10 · Dò bộ {label} trên Kaggle CPU

Gắn Dataset riêng tư chứa t10_input.zip, bật Internet và chọn **Save & Run All**.
Phiên tiếp theo gắn thêm t10_{group}_checkpoint.zip của chính nhóm này.
Tải hai file result.json và checkpoint.zip mang tiền tố t10_{group}_ trong Output.

Mỗi ca chạy 2.016 bước với seed người 73001. Notebook tự kiểm tra môi trường và đối chiếu
lệnh qua 576 bước trước khi dò. Nguồn HBD của nmindui (Apache-2.0).
Điểm neo và cách đổi bộ theo thời tiết tham khảo une-vie-à-viber."""
        first = setup.split("# Đặt đường dẫn")[0] + f"""
GROUP = "{group}"
INPUT_ROOT = Path("/kaggle/input")
OUTPUT = Path("/kaggle/working")
DEADLINE = time.time() + 8 * 3600 - 300
INPUT_OVERRIDE = None
BUNDLE_SHA = "{bundle_sha}"
MANIFEST_SHA = "{manifest_sha}"
MANIFEST_NAME = "{MANIFEST}"
WORKSPACE = Path("/tmp/t10") / MANIFEST_SHA / GROUP

""" + helpers + """
manifest = prepare_input()
print(f"Đã xác minh {len(manifest['files'])} tệp của gói T10.")
"""
        # Giữ nguyên byte manifest đã khóa để định danh checkpoint.
        first = first.replace('manifest = json.loads(raw)', 'WORKSPACE.mkdir(parents=True, exist_ok=True)\n    (WORKSPACE / MANIFEST_NAME).write_bytes(raw)\n    manifest = json.loads(raw)')
        last = """previous = single(INPUT_ROOT.rglob(f"t10_{GROUP}_checkpoint.zip"), "checkpoint của nhóm", optional=True)
if previous is None:
    header = single(INPUT_ROOT.rglob(f"t10_{GROUP}_receipts.json"), "checkpoint đã giải nén", optional=True)
    previous = header.parent if header else None
command = [python, "-X", "utf8", "-u", "-m", "research.t10.runner", GROUP, str(OUTPUT), str(DEADLINE)]
if previous:
    command.append(str(previous))
subprocess.run(command, env=env, cwd=WORKSPACE, check=True)
"""
        cells = []
        for i, source in enumerate((intro, first, install, last)):
            cell = dict(cell_type="code" if i else "markdown", source=source.splitlines(True), metadata={}, id=f"t10-{i}")
            if i:
                compile(source, "<ô Kaggle>", "exec")
                cell.update(execution_count=None, outputs=[])
            cells.append(cell)
        book = dict(nbformat=4, nbformat_minor=5, metadata=old["metadata"], cells=cells)
        (ROOT / "experiments/t10").mkdir(exist_ok=True)
        (ROOT / "experiments/t10" / f"t10_{group}.ipynb").write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def build(starter, synthetic, anchor_file):
    manifest = json.loads(from_t6("reports/tracks/t6_synthetic_manifest.json"))
    commit = manifest["starter_commit"]
    listing = git(starter, "ls-tree", "-r", "--name-only", commit, "smart_buildings").decode().splitlines()
    names = ["LICENSE", "NOTICE", "pyproject.toml"] + [n for n in listing if n.endswith((".py", ".proto"))
             and "/eval_suite/" not in n and not n.endswith("_test.py")]
    with tarfile.open(fileobj=io.BytesIO(git(starter, "archive", commit, "--", *names))) as tar:
        files = {"starter-kit/" + m.name: tar.extractfile(m).read() for m in tar if m.isfile()}
    files["research/energy/breakdown.py"] = from_t6("research/energy/breakdown.py")
    paths = [ROOT / "hvac/__init__.py"] + list((ROOT / "research/t10").glob("*.py"))
    for folder in ("common", "policies/v1_modular", "policies/v2_hot_guard", "policies/v3_cma",
                   "policies/v6_preflush", "policies/v24_regime_tuned"):
        paths.extend((ROOT / "hvac" / folder).glob("*.py"))
    paths.extend(ROOT / "hvac/policies/v0_baseline" / n for n in ("SOURCE.md", "LICENSE"))
    files.update({p.relative_to(ROOT).as_posix(): p.read_bytes() for p in paths})
    code_sha = digest(json.dumps({n: digest(v) for n, v in sorted(files.items())}, sort_keys=True).encode())
    anchors = {}
    mapping = {"T6_G01_02": "g01-02", "MILD": "MILD", "COLD": "COLD"}
    for node in ast.parse(anchor_file.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in mapping:
            anchors[mapping[node.targets[0].id]] = ast.literal_eval(node.value)
    assert len(anchors) == 3
    records = {r["seed"]: r for r in manifest["synthetic"]}
    groups, rooms, audit = {}, {}, []
    for group in TRAIN:
        groups[group] = []
        for seed in TRAIN[group] + HOLD[group]:
            row = records[seed]
            case = row["case"]
            artifacts = scenario(synthetic, row)
            count = cold_steps(row, starter, manifest)
            stage = "K1" if seed in TRAIN[group] else "K2"
            audit.append(dict(case=case, stage=stage, group=group, cold_steps=count, steps=2016))
            if stage == "K1":
                groups[group].append(case)
                rooms[case] = row["rooms"]
                files.update(artifacts)
                name = f"weather/csv/{row['climate']}.csv"
                files["starter-kit/smart_buildings/" + name] = (starter / "smart_buildings" / name).read_bytes()
    bundle = dict(starter_commit=commit, code_sha256=code_sha, groups=groups, rooms=rooms, anchors=anchors,
                  files={k: digest(v) for k, v in files.items()})
    files[MANIFEST] = json.dumps(bundle, sort_keys=True).encode()
    output = ROOT / "experiments/t10/t10_input.zip"
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output.with_suffix(".tmp"), "w") as archive:
        for name, content in sorted(files.items()):
            archive.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
    output.with_suffix(".tmp").replace(output)
    notebooks(digest(output.read_bytes()), digest(files[MANIFEST]))
    report(audit, anchors, output)


def report(audit, anchors, output):
    files = [output, *(ROOT / "experiments/t10").glob("t10_*.ipynb")]
    hashes = {p.name: digest(p.read_bytes()) for p in files}
    params = sorted(set().union(*anchors.values(), BOUNDS["warm"], BOUNDS["cold"]))
    table = {k: {"v6": getattr(V6Policy, k), "g01-02": anchors["g01-02"].get(k, getattr(V6Policy, k)),
                 **{a: anchors[a].get(k, getattr(V6Policy, k)) for a in ("MILD", "COLD")}} for k in params}
    conclusion = "Đi tiếp K1 trên Kaggle. Chưa có mức giảm đo được trên 12 ca dò và 11 ca để dành."
    limits = ("Nhóm lạnh dò trên ba dải thời tiết. Hai dải lặp ở tòa để dành khác, chỉ minneapolis_3 mới. "
              "T6 từng chọn g01-02 với building_1017 và building_1011, nên hai ca đó không độc lập cho điểm neo này.")
    folder = ROOT / "experiments/t10"
    folder.mkdir(parents=True, exist_ok=True)
    data = dict(conclusion=conclusion, k1_improvement=None, k2_improvement=None, selected=None, limits=limits,
                files=hashes, weather=audit, constants=table, bounds=BOUNDS)
    (folder / "t10.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    text = [f"# T10 · {conclusion}", "", "Mỗi ca có 2.016 bước. Bảng sau dùng CSV của T6, nội suy mỗi 5 phút từ mốc bắt đầu của ca rồi áp dụng EMA và vùng trễ của v24.", "",
            "| Tập | Nhóm | Ca | Bước lạnh | Tỷ lệ lạnh |", "|---|---|---|---:|---:|"]
    for r in audit:
        text.append(f"| {r['stage']} | {r['group']} | {r['case']} | {r['cold_steps']} | {r['cold_steps']/2016:.2%} |")
    text += ["", "## Hằng số trước K1", "", "MILD và COLD là điểm neo nguồn. Mỗi notebook chỉ chiếu các chiều của nhóm vào biên dò. Bộ đối diện dùng v6. Hai bộ thắng cuộc chờ đầu ra Kaggle.", "",
             "| Tham số | v6 | g01-02 | MILD | COLD |", "|---|---:|---:|---:|---:|"]
    for k, values in table.items():
        text.append("| " + k + " | " + " | ".join(f"{v:.8g}" for v in values.values()) + " |")
    text += ["", "## Ảnh hưởng lên lệnh", "",
             "Loại SETBACK_WARM và SETBACK_COLD. HbdSchedule chỉ trả hai biên này khi engaged=False. HbdDispatch trả lệnh tắt ở nhánh đó. Preflush tính lệnh riêng từ biên tiện nghi và nhiệt độ, độc lập với hai biên idle.",
             "", "Mỗi nhóm còn 9 chiều. BASE_MARGIN và MARGIN_SIGMA đổi biên tiện nghi. Hai hệ số LEAD đổi thời điểm khởi động. ELECTRIC_WEIGHT đổi chi phí chọn lệnh AHU. GAIN_RATE và DISTURBANCE_RATE đổi dự báo nhiệt dùng trong dispatch. MASS_W_PER_M2K đổi coupling. EMPTY_CONFIRM_HOURS đổi thời điểm ngắt khi phòng trống. HOT_WATER_ACTIVE đổi điểm đặt nước nóng.",
             "", limits, "", "Nguồn HBD của nmindui (Apache-2.0). Điểm neo MILD/COLD và cách đổi bộ tham khảo une-vie-à-viber. Chủ dự án cần kiểm tra giấy phép trước khi phát hành bài nộp.", "", "## SHA-256", ""]
    text.extend(f"- {k} · `{v}`" for k, v in hashes.items())
    (folder / "t10.md").write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("starter", "synthetic", "anchors"):
        parser.add_argument("--" + arg, required=True, type=Path)
    args = parser.parse_args()
    build(args.starter.resolve(), args.synthetic.resolve(), args.anchors.resolve())
