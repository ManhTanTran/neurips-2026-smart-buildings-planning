"""Gói ba notebook Kaggle độc lập để kiểm tra v6 và hai mức nới trên seed mới."""
from hashlib import sha256
import json

from tools.build_t11_depths import MANIFEST, ORIGINAL, POLICY, SOURCE_SHA, unpack
from tools.build_t11_occupancy import RUN, embedded, pack

SEED = 74112
LEVELS = {"v6": 0., "1p5k": 1.5, "2k": 2.}
EXPERIMENT = "research/t11_occupancy/experiment.py"
SESSION = "research/t11_occupancy/session.py"
# Xếp các ca lâu nhất lên trước. Bảng kết quả vẫn giữ thứ tự của bộ thử gốc.
ORDER = (6, 7, 5, 4, 0, 1, 2, 3)

SINGLE_REPORT = '''def report(out, fingerprint, cases, saved):
    config = json.loads((ROOT / MANIFEST).read_bytes())
    arm = config["arm"]
    rows = []
    for case in cases:
        if (case, arm) not in saved:
            continue
        t = load_trace(saved[case, arm], case, arm)
        rows.append(dict(case=case, arm=arm, seed=SEED, extra_k=config["extra_k"],
                         score=float(t["score"].mean()), energy=float(t["energy"].mean()),
                         carbon=float(t["carbon"].mean()), comfort=float(t["comfort"].mean()),
                         relaxed=int(t["relaxed"].sum()), errors=int(t["relaxed_errors"].sum()),
                         people_sha=str(t["people_sha"]), initial_sha=str(t["initial_sha"])))
    result = dict(manifest_sha=fingerprint, seed=SEED, steps_per_arm=STEPS, cases=cases,
                  label=config["label"], extra_k=config["extra_k"], arm=arm,
                  complete=len(rows)==len(cases), finished=len(rows),
                  score=sum(r["score"] for r in rows)/len(rows) if rows else None)
    if rows:
        with (out / f"{PREFIX}_cases.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            table = csv.DictWriter(stream, fieldnames=rows[0])
            table.writeheader()
            table.writerows(rows)
    (out / f"{PREFIX}_result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8")
    return result


'''

VIEW = '''import pandas as pd
from IPython.display import display

result = json.loads((output / "t11_occupancy_result.json").read_text())
print(f"{result['label']} · Seed {result['seed']} · Đã chấm {result['finished']}/{len(result['cases'])} ca.")
if not result["complete"]:
    print("Chưa đủ dữ liệu. Hãy gắn lại checkpoint của đúng notebook và chạy tiếp.")
else:
    cases = pd.read_csv(output / "t11_occupancy_cases.csv")
    print(f"Điểm trung bình {result['score']:.9f} · Nới {cases.relaxed.sum()} lượt phòng, trong đó {cases.errors.sum()} lượt còn người.")
    cols = dict(case="Ca", score="Điểm", energy="Năng lượng", carbon="Carbon",
                comfort="Tiện nghi", relaxed="Lượt nới", errors="Nới nhầm")
    display(cases[list(cols)].rename(columns=cols).round(9))
print("Tệp kết quả", *[f.name for f in sorted(output.glob("t11_occupancy_*"))], sep="\\n")
'''


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Không nhận diện được chuỗi duy nhất {old}.")
    return source.replace(old, new)


def prepare(depth):
    book = json.loads(ORIGINAL.read_text(encoding="utf8"))
    files, info = unpack(book)
    if sha256(files[MANIFEST]).hexdigest() != SOURCE_SHA:
        raise ValueError("Sai phiên bản bộ thử T11 gốc.")
    arm = "B" if depth else "A"
    label = "T11 " + f"{depth:g}".replace(".", ",") + " K" if depth else "v6 Rule"
    for case in info["cases"]:
        gin = f"starter-kit/smart_buildings/training_scenarios/{case}/config.gin"
        files[gin] = once(files[gin], b"  seed = 74111\n", f"  seed = {SEED}\n".encode())
    files[EXPERIMENT] = once(files[EXPERIMENT], b"SEED = 74111\n", f"SEED = {SEED}\n".encode())
    if depth:
        files[POLICY] = once(files[POLICY], b"    EXTRA_K = 0.5\n", f"    EXTRA_K = {depth:.1f}\n".encode())
    runner = files[SESSION].decode()
    runner = runner[:runner.index("def report(")] + SINGLE_REPORT + runner[runner.index("def session():"):]
    runner = once(runner, 'jobs = [(c, a) for c in cases for a in "AB"]',
                  'jobs = [(cases[i], json.loads(manifest)["arm"]) for i in ' + repr(ORDER) + ']')
    runner = once(runner, "Đã đối chiếu {result['pairs']}/{len(cases)} cặp.",
                  "Đã chấm {result['finished']}/{len(cases)} ca.")
    files[SESSION] = runner.encode()
    for key in (EXPERIMENT, POLICY, SESSION):
        compile(files[key], key, "exec")
    info.update(seed=SEED, extra_k=depth, label=label, arm=arm, source_manifest=SOURCE_SHA)
    info["files"] = {n: sha256(v).hexdigest() for n, v in files.items() if n != MANIFEST}
    files[MANIFEST] = json.dumps(info, sort_keys=True, indent=2).encode()
    return book, files, info


def build(tag, depth):
    book, files, info = prepare(depth)
    label = info["label"]
    intro = f"""# {label} · Kiểm tra T11 trên seed {SEED}

Chạy riêng **{label}** trên Kaggle CPU. Bật Internet để cài thư viện và chọn **Save & Run All**. Không cần đầu vào cho lần đầu. Khi chạy tiếp, chỉ gắn checkpoint của đúng phiên bản và mức nới này.

- So sánh v6 Rule, T11 1,5 K và T11 2 K trên cùng tám tòa T6. Mỗi notebook chấm một cấu hình từ 06h Chủ nhật tới 06h thứ Bảy, 1.728 bước mỗi ca. Điểm thấp hơn tốt hơn.
- v6 chạy nguyên bản. T11 chỉ nới biên nóng ở phòng được xác định trống khi quan sát còn ít nhất 5 người trong tòa, đang cấp lạnh trên mức sàn và van sưởi đóng. Chỉ can thiệp 13h–19h thứ Hai đến thứ Năm. Nhãn người theo phòng chỉ dùng để chấm sau khi ra lệnh.
- Tải checkpoint ZIP, JSON và CSV. Ghép theo ca giữa ba phiên, kiểm tra trạng thái ban đầu, số người và lệnh trước lần nới đầu tiên. Không nộp bài lên bảng xếp hạng.

Gói nhúng dùng Heat-Balance Dispatch của nmindui và starter-kit 1fb7560, kèm giấy phép và nguồn."""
    for i, src in [(0, intro), (2, embedded(pack(files))), (4, f'print("Đang chấm {label} · seed {SEED}")\n' + RUN), (5, VIEW)]:
        book["cells"][i]["source"] = src.splitlines(True)
    for cell in book["cells"][1:]:
        compile("".join(cell["source"]), cell["id"], "exec")
    dst = ORIGINAL.parents[1] / "experiments/t11" / f"t11_{SEED}_{tag}.ipynb"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    print("Đã tạo", dst.name, "· SHA-256 manifest", sha256(files[MANIFEST]).hexdigest())


if __name__ == "__main__":
    for tag, depth in LEVELS.items():
        build(tag, depth)
