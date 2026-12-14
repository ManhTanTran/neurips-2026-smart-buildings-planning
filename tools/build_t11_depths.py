"""Tạo hai notebook chỉ thay mức nới của T11 từ gói 0,5 K đã chấm."""
import base64
from hashlib import sha256
import io
import json
import lzma
from zipfile import ZipFile

from tools.build_t11_occupancy import MANIFEST, ROOT, RUN, embedded, pack

ORIGINAL = ROOT / "notebooks/t11_occupancy_kaggle.ipynb"
SOURCE_SHA = "aaaff43a9c3a2241dc4c9da524179c628b1f7beb9237e382a1593f4b3ae20757"
HEADER_SHA = "15b0fd764f6c5f1831843e94b6affbb40033d1e66f6c6d244e79f5fa13142449"
POLICY = "hvac/policies/t11_occupancy/policy.py"
DEPTHS = {"1k": 1., "1p5k": 1.5}

# Không nhập nhánh B của lần chạy trước. Chỉ dùng v6 có biên nhận đúng bản gốc.
PREPARE = '''header_name = "t11_occupancy_checkpoint.json"
archive_name = "t11_occupancy_checkpoint.zip"
fingerprint = sha256((workspace / header).read_bytes()).hexdigest()
env.pop("T11_OCC_RESUME", None)
prior = []
current = []
for path in [*inputs.rglob(archive_name), *inputs.rglob(header_name)]:
    if path.name == archive_name:
        with ZipFile(path) as z:
            data = z.read(header_name)
    else:
        data = path.read_bytes()
        path = path.parent
    if json.loads(data)["manifest_sha"] == fingerprint:
        current.append(path)
    elif sha256(data).hexdigest() == manifest["v6_header_sha256"]:
        prior.append((path, json.loads(data)))
if len(current) > 1:
    raise ValueError("Chỉ gắn một checkpoint cùng mức nới.")
if current:
    env["T11_OCC_RESUME"] = str(current[0])
    print("Chạy tiếp cùng mức nới từ", current[0])
elif prior:
    path, source = prior[0]
    if source["manifest_sha"] != manifest["v6_source_manifest"]:
        raise ValueError("Sai nguồn v6.")
    cache = workspace / "v6"
    cache.mkdir(exist_ok=True)
    digests = {}
    for case in manifest["cases"]:
        name = case.replace("/", "__") + "_A.npz"
        if path.is_dir():
            raw = (path / name).read_bytes()
        else:
            with ZipFile(path) as z:
                raw = z.read(name)
        if sha256(raw).hexdigest() != source["files"][name]:
            raise ValueError(f"Sai SHA-256 v6 ở {case}.")
        (cache / name).write_bytes(raw)
        digests[name] = source["files"][name]
    (cache / header_name).write_text(json.dumps(dict(manifest_sha=fingerprint, files=digests)))
    env["T11_OCC_RESUME"] = str(cache)
    print(f"Đã kiểm tra và dùng lại {len(digests)} biên nhận v6 từ lượt 0,5 K.")
else:
    print("Không có checkpoint phù hợp. Chạy lại cả v6 và T11 trên Kaggle.")
'''


def unpack(book):
    code = "".join(book["cells"][2]["source"])
    blob = base64.b64decode(code.split('"""')[1])
    if f'expected = "{sha256(blob).hexdigest()}"' not in code:
        raise ValueError("Mã băm gói nhúng không khớp.")
    with ZipFile(io.BytesIO(lzma.decompress(blob))) as z:
        files = {name: z.read(name) for name in z.namelist()}
    info = json.loads(files[MANIFEST])
    actual = {n: sha256(raw).hexdigest() for n, raw in files.items() if n != MANIFEST}
    if actual != info["files"]:
        raise ValueError("Tệp nhúng không khớp manifest.")
    return files, info


def build(tag, depth):
    book = json.loads(ORIGINAL.read_text(encoding="utf8"))
    files, info = unpack(book)
    if sha256(files[MANIFEST]).hexdigest() != SOURCE_SHA:
        raise ValueError("Cần đúng gói T11 0,5 K đã chấm.")
    old = b"    EXTRA_K = 0.5\n"
    if files[POLICY].count(old) != 1:
        raise ValueError("Không nhận diện được tham số nới.")
    files[POLICY] = files[POLICY].replace(old, f"    EXTRA_K = {depth:.1f}\n".encode())
    compile(files[POLICY], POLICY, "exec")
    info["files"][POLICY] = sha256(files[POLICY]).hexdigest()
    info.update(extra_k=depth, v6_header_sha256=HEADER_SHA, v6_source_manifest=SOURCE_SHA)
    files[MANIFEST] = json.dumps(info, sort_keys=True, indent=2).encode()
    label = f"{depth:g}".replace(".", ",") + " K"
    cells = book["cells"]
    intro = "".join(cells[0]["source"]).replace("0,5 K", label).replace("# T11 ·", f"# T11 {label} ·")
    intro += ("\n\nNếu gắn Output của tantranmanh/t11-occupancy-v6-ab phiên bản 1, "
              "notebook xác minh rồi dùng lại riêng tám kết quả v6. "
              "Nếu không gắn, notebook tự chạy cả hai nhánh. "
              "Khi chạy tiếp, ưu tiên checkpoint đúng mức nới.")
    run = PREPARE + RUN[RUN.index('env["T11_OCC_WORKERS"]'):]
    cells[0]["source"] = intro.splitlines(True)
    cells[2]["source"] = embedded(pack(files)).splitlines(True)
    cells[4]["source"] = (f'print("Đang đánh giá T11 {label} so với v6.")\n' + run).splitlines(True)
    cells[5]["source"].insert(0, f'print("Kết quả T11 {label} so với v6")\n')
    for cell in cells[1:]:
        compile("".join(cell["source"]), cell["id"], "exec")
    file = ORIGINAL.parents[1] / "experiments/t11" / f"t11_occupancy_{tag}.ipynb"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    print("Đã tạo", file.name, "· SHA-256 manifest", sha256(files[MANIFEST]).hexdigest())


if __name__ == "__main__":
    for tag, depth in DEPTHS.items():
        build(tag, depth)
