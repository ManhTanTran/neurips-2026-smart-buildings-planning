"""Đóng gói P1 ngoại tuyến, giữ nguyên gói chấm và bộ ghi của P0."""
import base64
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import nbformat as nb

root=Path(__file__).resolve().parent
source=root/"t12_p0_cpu.ipynb"
assert sha256(source.read_bytes()).hexdigest()=="200542e5e9cafedf3cbb7c0fc172725158d298365528f75d8f5017c7f2661d74"
book=nb.read(source,4)
cell=book.cells[2].source
blob=base64.b85decode(cell.split('"""')[1])
assert sha256(blob).hexdigest()==cell.split('"')[1]
with ZipFile(io.BytesIO(lzma.decompress(blob))) as z:
    files={k:z.read(k) for k in z.namelist()}
manifest=json.loads(files.pop("manifest.json"))
for name,data in files.items():
    assert sha256(data).hexdigest()==manifest["files"][name]
for name in ("p1_run.py","p1_policy.py"):
    files[name]=(root/name).read_bytes()
    compile(files[name],name,"exec")
    manifest["files"][name]=sha256(files[name]).hexdigest()
manifest["jobs"]=[[s,a] for s in (73001,73002) for a in ("v23c","a","p1")]
files["manifest.json"]=json.dumps(manifest,indent=2).encode()
buf=io.BytesIO()
with ZipFile(buf,"w") as z:
    for name,data in sorted(files.items()):
        z.writestr(ZipInfo(name),data)
payload=lzma.compress(buf.getvalue())
cell=cell.replace(cell.split('"')[1],sha256(payload).hexdigest())
cell=cell.replace(cell.split('"""')[1],base64.b85encode(payload).decode())
book.cells[2].source=cell.replace('p0_manifest.json','p1_manifest.json').replace('gói P0','gói P1')
book.cells[0].source="""# T12 · P1 · Dự phòng hồi nhiệt theo phòng

Kaggle CPU riêng tư. Bật Internet để cài thư viện. Chạy Minneapolis 1015, hai seed 73001 và 73002, mỗi seed gồm v23c, a và P1 trong 7 ngày. Cả 6 lượt thử 4 bước phải đạt trước khi chấm dài.

P1 dùng sáu lần đọc đầu buổi để chọn dự phòng cho lần khởi động sau. Phòng lạnh quá 0,25 K trong 2–3 mẫu nhận thêm 1 bước, từ 4 mẫu nhận 2 bước. Không có lịch sử thì giữ v23c.

Hiệu bằng đối chứng trừ P1. Số dương là P1 giảm chi phí. Đơn vị bằng một phần triệu điểm tuần. Phân khung theo giờ đo reward."""
book.cells[4].source=book.cells[4].source.split("delta =")[0].replace('"p0.py"','"p1_run.py"')+'''delta = pd.read_csv(output / "doi_chung_tru_p1.csv")
print("Chênh lệch cả tuần")
display(delta[delta.end == 24].query("start == 0"))
print("Chênh lệch theo khung giờ đo")
display(delta[delta.end != 24])
rooms = pd.read_csv(output / "phong_p1.csv")
print("Số lượt phòng thay đổi dự phòng và số mẫu lạnh")
display(rooms.groupby(["seed","arm"])[["early_steps","one_steps","two_steps","cold_06_10","cold_full"]].sum())
'''
for c in book.cells[1:]:
    compile(c.source,"cell","exec")
nb.validate(book)
out=root/"t12_p1_cpu.ipynb"
rebuilt = Path(__file__).resolve().parents[2] / "experiments/t12" / out.name
rebuilt.parent.mkdir(parents=True, exist_ok=True)
rebuilt.write_bytes(nb.writes(book).encode())
assert out.stat().st_size<1000000
print("Đã tạo",out.name,out.stat().st_size,"byte",sha256(out.read_bytes()).hexdigest())
