"""Đóng gói các phép đo hồi phục T11 trên tám tòa khác, chỉ chấm trong Kaggle."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

import yaml

from tools.build_t11_occupancy import ROOT, T6, MANIFEST, RUN, git, scenario, embedded, pack
from tools.build_t11_seed import (EXPERIMENT, SESSION, POLICY, SEED, ORDER, VIEW, once,
                                  prepare)

SCENARIOS = "starter-kit/smart_buildings/training_scenarios/"
# Theo thứ tự tám chuỗi thời tiết của lần chạy trước.
BUILDINGS = (1006, 1015, 1007, 1021, 1022, 1013, 1028, 1030)
RESERVED = {1000, 1019, 1001, 1020, 1004, 1017, 1011, 1026, 1002, 1003, 1009}
STEPS = 2880
SNAPSHOTS = (1308, 1524, 1728, 2304, 2460, 2592, 2880)
TAGS = {"v6": "v6", "v6-t11": "v6 + T11 1,5 K"}


def new_cases(files, cfg, synthetic):
    records = json.loads(git(ROOT, "show", T6 + ":reports/tracks/t6_synthetic_manifest.json"))["synthetic"]
    source = {r["seed"]: r for r in records}
    old = {r["seed"] for r in records if r["case"] in cfg["cases"]}
    if set(source) - old - RESERVED != set(BUILDINGS):
        raise ValueError("Sai nhóm tòa mới hoặc trùng nhóm để dành.")
    if len({source[i]["geometry_sha256"] for i in old | set(BUILDINGS)}) != 16:
        raise ValueError("Có mặt bằng trùng nhau.")
    moved, provenance = {}, []
    for number, template in zip(BUILDINGS, cfg["cases"], strict=True):
        record = source[number]
        original = record["case"]
        name = original.split("/")[0] + "/" + template.split("/")[1]
        weather = yaml.safe_load(files[SCENARIOS + template + "/config.yaml"])["weather"]
        local = scenario(synthetic, record)
        prefix = SCENARIOS + original + "/"
        config = yaml.safe_load(local[prefix + "config.yaml"])
        before = config["weather"]
        config.update(name=name, weather=weather)
        gin = local[prefix + "config.gin"].decode().replace(original, name)
        for key in ("weather_csv", "start_timestamp"):
            gin = once(gin, before[key], weather[key])
        gin = once(gin, f"\nconvection_coefficient = {before['convection_coefficient']}\n",
                   f"\nconvection_coefficient = {weather['convection_coefficient']}\n")
        gin = once(gin, "  seed = 74111\n", f"  seed = {SEED}\n")
        if "num_days_in_episode = 30" not in gin or re.search(r"[A-Za-z]:[/\\]Users", gin):
            raise ValueError(f"Cấu hình không hợp lệ ở {name}.")
        local[prefix + "config.gin"] = gin.encode()
        local[prefix + "config.yaml"] = yaml.safe_dump(config).encode()
        moved.update({key.replace(original, name): raw for key, raw in local.items()})
        provenance.append(dict(case=name, source=original, weather_from=template,
                               start=weather["start_timestamp"], geometry_sha256=record["geometry_sha256"],
                               area_m2=record["area_m2"], rooms=record["rooms"]))
    for key in list(files):
        if key.startswith(SCENARIOS):
            del files[key]
    files.update(moved)
    cfg.update(cases=[r["case"] for r in provenance], buildings=provenance)


def build(tag, synthetic):
    book, files, cfg = prepare(1.5)
    active = tag.endswith("-t11")
    label = TAGS[tag]
    new_cases(files, cfg, synthetic)
    code = files[EXPERIMENT].decode()
    code = re.sub(r"^BUILDINGS = .+$", f"BUILDINGS = {BUILDINGS}", code, flags=re.M)
    code = once(code, "STEPS = 6 * 288", f"STEPS = {STEPS}\nSNAPSHOTS = {SNAPSHOTS}")
    code = once(code, "if step in (TAIL - 1, STEPS - 1):", "if step + 1 in SNAPSHOTS:")
    code = once(code, "thermal_k=np.asarray(recorder.thermal))",
                "thermal_k=np.asarray(recorder.thermal)[[1, -1]],\n"
                "                            thermal_ends=SNAPSHOTS, thermal_history=np.asarray(recorder.thermal))")
    code = code.replace("sat06", "wed06")
    files[EXPERIMENT] = code.encode()
    files[SESSION] = once(files[SESSION], repr(ORDER).encode(), b"(5, 6, 4, 7, 1, 3, 2, 0)")
    cfg.update(steps=STEPS, snapshots=SNAPSHOTS, arm="B" if active else "A", label=label,
               extra_k=1.5 if active else 0., tag=tag)
    cfg["files"] = {n: sha256(v).hexdigest() for n, v in files.items() if n != MANIFEST}
    files[MANIFEST] = json.dumps(cfg, sort_keys=True, indent=2).encode()
    for n, v in files.items():
        if n.endswith(".py"):
            compile(v, n, "exec")
    intro = f"""# Hồi phục sau khi nới biên nóng · {label}

**Kaggle CPU** · Bật Internet để cài thư viện, chọn Save & Run All. Notebook chạy một cấu hình, không nộp bài. Mã và dữ liệu được nhúng sẵn.

- Tám mặt bằng khác nhóm T11 cũ. Giữ tám chuỗi thời tiết và seed người {SEED}. Mỗi lượt chạy 2.880 bước năm phút, từ 06h Chủ nhật đến 06h thứ Tư tuần kế tiếp.
- Đối chứng dùng nguyên bộ điều khiển. Với T11, chỉ nới 1,5 K ở phòng suy đoán trống từ 13h đến trước 19h thứ Hai–thứ Năm tuần đầu khi đủ điều kiện. Không nới thêm trong 131 giờ cuối. Đo lại ở mốc sáu ngày và theo dõi thêm 96 giờ qua hai ngày làm việc.
- Tải CSV, JSON và checkpoint để ghép ca theo tòa và lịch người. Nếu chưa xong, gắn riêng checkpoint của đúng cấu hình này để chạy tiếp. Điểm càng thấp càng tốt.

Nguồn HBD của nmindui theo Apache 2.0, starter-kit 1fb7560."""
    for i, src in [(0, intro), (2, embedded(pack(files))), (4, f'print("Đang chấm {label} · 10 ngày")\n' + RUN), (5, VIEW)]:
        book["cells"][i]["source"] = src.splitlines(True)
    for cell in book["cells"][1:]:
        compile("".join(cell["source"]), cell["id"], "exec")
    dst = ROOT / "experiments/t11" / f"t11_recovery_{tag}.ipynb"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    print("Đã tạo", dst.name, dst.stat().st_size, "byte · SHA-256 manifest", sha256(files[MANIFEST]).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", type=Path, default=ROOT / "experiments/synthetic/t6")
    parser.add_argument("--tags", nargs="+", choices=tuple(TAGS), default=list(TAGS))
    args = parser.parse_args()
    for name in args.tags:
        build(name, args.synthetic)
