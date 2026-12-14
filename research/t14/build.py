"""Đóng gói T14, chỉ cần chạy khi thay đổi mã."""
import base64
from hashlib import sha256
from io import BytesIO
import json
import lzma
import os
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import nbformat as nb
from metrics import jobs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
T6 = Path(os.environ.get("T14_T6", Path.home()/".codex/worktrees/t6"/ROOT.name/"experiments/synthetic/t6/scenarios"))
T11 = ROOT.parent/"T11-occupancy-recovery/v6/t11_recovery_v6.ipynb"
TARGET = ROOT/"notebooks/t14_k1.ipynb"
V23 = "e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e"


def checked(data, digest):
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Sai SHA-256, cần {digest}")
    return data


def cells(path, digest):
    return ["".join(c["source"]) for c in json.loads(checked(path.read_bytes(), digest))["cells"]]


def controllers():
    src = cells(ROOT/"kaggle_submission/v23c_t6_g01_02.ipynb", V23)
    original = "\n\n".join(src[2:9]).replace("from kaggle_evaluation import smart_buildings_inference_server", "").replace(", smart_buildings_inference_server.Policy", "")
    anchor = "            low, high = comfort_low.copy(), comfort_high.copy()"
    if original.count(anchor) != 1:
        raise ValueError("Không xác định được điểm ghép v23c")
    modified = "from adapter import adjust\n" + original.replace(anchor, anchor + "\n            low, high = adjust(self, low, high, margin)")
    return original, modified


def pack():
    old = cells(T11, "332200027b334afc4828c12ed3cfa5958f678675a32b4dad418bef52ce70afff")
    blob = base64.b64decode(old[2].split('"""')[1])
    z = ZipFile(BytesIO(lzma.decompress(checked(blob, "aa12bebe54d1ea7fc6bc6bbb2df359d528514862c0c3cd12f5564b4c2867d6cc"))))
    m = json.loads(z.read("t11_occupancy_manifest.json"))
    scenes = "starter-kit/smart_buildings/training_scenarios/"
    files = {k: checked(z.read(k), v) for k,v in m["files"].items()
             if k.startswith("starter-kit/") and not k.startswith(scenes)}
    weather = "starter-kit/smart_buildings/weather/csv/minneapolis.csv"
    files[weather] = checked((ROOT/weather).read_bytes(), "d9bcee725631054802e075dca472833f65980fa511814c00cf1c7d87412834e0")
    plan = jobs("K0")+jobs("K1")
    for case, seed in sorted({(j[1], j[2]) for j in plan}):
        folder = T6/case
        dest = scenes + f"{case}_{seed}"
        for k in ("floor_plan.npy", "zone_map.npy"):
            files[dest+"/"+k] = (folder/k).read_bytes()
        gin = (folder/"config.gin").read_text("utf-8")
        prefix = gin.split('floor_plan_filepath = "')[1].split('/floor_plan.npy')[0]
        anchor = "randomized_occupancy/RandomizedArrivalDepartureOccupancy:"
        gin = gin.replace(prefix, dest).replace(anchor, anchor+f"\n  seed = {seed}")
        if gin.count(dest) != 3 or gin.count(anchor) != 1 or ":/" in gin:
            raise ValueError(f"Đường dẫn không hợp lệ {case}")
        files[dest+"/config.gin"] = gin.replace(dest, dest.removeprefix("starter-kit/")).encode()
        yaml = (folder/"config.yaml").read_text("utf-8")
        root = prefix.removesuffix("/"+case)
        files[dest+"/config.yaml"] = yaml.replace(root.replace("/", "\\"), scenes.rstrip("/")).replace(root, scenes.rstrip("/")).encode()
    files["LICENSE-HBD.txt"] = z.read("hvac/policies/v0_baseline/LICENSE")
    code = z.read("research/energy/breakdown.py").decode().replace("\r", "").split("if __name__")[0]
    code = code.replace("parents[2]", "parent")
    files["breakdown.py"] = (code[:code.index("    if policy_type")] + code[code.index("    config = Path"):]).encode()
    for k, source in zip(("controller.py", "modified.py"), controllers()):
        files[k] = source.encode()
    for k in ("adapter.py", "runner.py", "metrics.py"):
        files[k] = (HERE/k).read_text("utf-8-sig").encode()
    manifest = dict(v23c_sha=V23, jobs=plan, files={k: sha256(v).hexdigest() for k,v in files.items()})
    files["manifest.json"] = json.dumps(manifest, indent=2, sort_keys=True).encode()
    buffer = BytesIO()
    with ZipFile(buffer, "w") as out:
        for k, data in sorted(files.items()):
            if k.endswith(".py") and "/" not in k:
                compile(data, k, "exec")
            out.writestr(ZipInfo(k), data)
    payload = lzma.compress(buffer.getvalue())
    return old, payload


def build():
    old, payload = pack()
    book = nb.v4.new_notebook(metadata={"kernelspec":dict(name="python3",display_name="Python 3",language="python")})
    def add(source, markdown=False):
        if not markdown:
            compile(source, "cell", "exec")
        cell = (nb.v4.new_markdown_cell if markdown else nb.v4.new_code_cell)(source)
        cell.id = f"t14-{len(book.cells)}"
        book.cells.append(cell)
    add("""# T14 · Đo tác động của biên tiện nghi v23c
Chọn **CPU**, bật **Internet** để cài thư viện, rồi **Run All**. Không cần gắn dataset. Dùng Python 3.12. Mặc định chạy 2 tiến trình, có thể đặt WORKERS = 1 nếu thiếu RAM. Đặt RUN_K1 = False để chỉ kiểm tra K0.

K0 so khớp từng bước trước khi mở K1. K1 gồm 30 lượt, mỗi lượt 7 ngày. Kết quả ghi vào /kaggle/working/t14 và t14_results.zip. Để tiếp tục, gắn đầu ra phiên trước có thư mục t14 hoặc tệp ZIP. Chỉ dùng kết quả cùng manifest và đúng checksum.""", True)
    add(old[1].replace("t11-occ-", "t14-").replace("WORKERS = 2","WORKERS = 2\nRUN_K1 = True"))
    add("""# Gói simulator, 7 cấu hình tòa–seed và controller đã khóa
expected = "%s"
blob = base64.b85decode('''%s''')
if sha256(blob).hexdigest() != expected:
    raise ValueError("Sai checksum gói T14")
with ZipFile(io.BytesIO(lzma.decompress(blob))) as z:
    z.extractall(workspace)
manifest = json.loads((workspace/"manifest.json").read_bytes())
for k, v in manifest["files"].items():
    if sha256((workspace/k).read_bytes()).hexdigest() != v:
        raise ValueError(f"Sai checksum {k}")
print("Đã xác minh gói T14 và", len(manifest["jobs"]), "lượt dự kiến.")""" % (sha256(payload).hexdigest(), base64.b85encode(payload).decode()))
    install = old[3].replace("T11","T14").replace("if not python:", """if not python:
    print("Đang chuẩn bị Python 3.12 bằng uv…")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv"], check=True)
    subprocess.run([sys.executable, "-m", "uv", "python", "install", "3.12"], check=True)
    python = subprocess.check_output([sys.executable, "-m", "uv", "python", "find", "3.12"], text=True).strip()
if not python:""")
    add(install)
    add('''import pandas as pd
from IPython.display import display
result = output/"t14"
result.mkdir(exist_ok=True)
source = (workspace/"manifest.json").read_bytes()
if (result/"manifest.json").exists() and (result/"manifest.json").read_bytes() != source:
    raise ValueError("Đầu ra hiện tại thuộc phiên bản khác, hãy mở phiên mới.")
(result/"manifest.json").write_bytes(source)
def restore(read, names):
    if "manifest.json" not in names or read("manifest.json") != source:
        return
    for job in manifest["jobs"]:
        tag = "_".join(map(str, job)).replace("/", "__")
        key, sig = tag+".npz", tag+".sha256"
        if {key,sig} <= names and not (result/key).exists():
            raw = read(key)
            if sha256(raw).hexdigest() == read(sig).decode():
                (result/key).write_bytes(raw)
                (result/sig).write_bytes(read(sig))
for path in inputs.rglob("t14/manifest.json"):
    restore(lambda k: (path.parent/k).read_bytes(), {p.name for p in path.parent.iterdir()})
for path in inputs.rglob("t14_results.zip"):
    with ZipFile(path) as z:
        restore(z.read, set(z.namelist()))
def run_phase(phase):
    assert WORKERS in (1,2)
    try:
        subprocess.run([python, "-B", "-u", "runner.py", phase, str(WORKERS)],
                       cwd=workspace, env=env, check=True, timeout=max(1, deadline-time.time()))
    finally:
        shutil.make_archive(str(output/"t14_results"), "zip", result)
def table(label):
    return pd.read_csv(result/(label+".csv"))
print("Số lượt đã có trên đĩa", len(list(result.glob("*.npz"))))''')
    add("## K0 · Kiểm tra 3 cặp × 576 bước\nSo lệnh, bộ nhớ nhiệt, preflush và chi phí. rate là bước/giây sau bước đầu. rss_mb là RAM đỉnh mỗi tiến trình.", True)
    add('''run_phase("K0")
k0 = table("K0_ca")
display(k0)
seconds = (60480/k0.rate.median()+30*k0.init_s.median())/WORKERS
print(f"Ước tính K1 khi chưa có cache, gồm dự phòng 25% · {1.25*seconds/3600:.2f} giờ")''')
    add("""## K1 · Tách riêng sưởi và làm mát
Biên ±0,10 K giữ cố định trên các bước hợp lệ. gain_pct dương là tốt. delta là biến thể trừ gốc. changed_pct so lệnh trên hai quỹ đạo ghép cặp, có cả ảnh hưởng tích lũy. clip_pct là tỷ lệ phòng bị chặn trung bình trên bước hợp lệ. hot/cold là tổng độ lệch K × số người theo bước, không phải điểm phạt. Các cột công suất trong bảng giờ đã quy đổi thành kWh.

Chỉ cân nhắc PPO nếu cùng biến thể giảm ≥0,5% trên một ca ở cả hai seed và lựa chọn tốt thay đổi theo trạng thái. So sánh theo giờ chỉ dùng để chẩn đoán.""", True)
    add('''if RUN_K1:
    run_phase("K1")
    display(table("K1_sang_loc"), table("K1_hieu_ung"))
    h = table("K1_gio")
    display(h[h.arm=="base"].pivot(index=["case","seed"],columns="hour",values="comfort"))
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(3,1,figsize=(13,9),sharex=True)
    for ax, (case, g) in zip(axes, h.groupby("case")):
        g.groupby(["hour","arm"]).delta_score.mean().unstack().drop(columns="base").plot(ax=ax)
        ax.axhline(0,color="black",lw=.6)
        ax.set(title=case, ylabel="Chênh lệch chi phí", xlabel="Giờ")
    plt.tight_layout()
    plt.show()
else:
    print("Đã dừng sau K0 theo cấu hình.")
print("Tải kết quả tại", output/"t14_results.zip")''')
    nb.validate(book)
    nb.write(book, TARGET)
    print("Đã tạo", TARGET, TARGET.stat().st_size, "byte")


if __name__ == "__main__":
    build()


