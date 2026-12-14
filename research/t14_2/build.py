"""Đóng gói T14.2 từ notebook T14.1 đã xác minh."""
import base64
from hashlib import sha256
from io import BytesIO
import json
import lzma
from pathlib import Path
from zipfile import ZipFile,ZipInfo
import nbformat as nb

HERE=Path(__file__).resolve().parent
BOOKS=HERE.parents[1]/"notebooks"
raw=(BOOKS/"t14_1_lead_cpu.ipynb").read_bytes()
assert sha256(raw).hexdigest()=="a78f731987773abd9c69ff7c41701e5d488a5b2c4a70ab61ee887209423ad416"
book=nb.reads(raw.decode(),as_version=4)
c=book.cells[:4]
blob=base64.b85decode(c[2].source.split("'''")[1])
z=ZipFile(BytesIO(lzma.decompress(blob)))
m=json.loads(z.read("manifest.json"))
files={k:z.read(k) for k in m["files"] if k not in ("runner.py","metrics.py","breakdown.py")}
assert all(sha256(v).hexdigest()==m["files"][k] for k,v in files.items())
files["trial.py"]=(HERE/"trial.py").read_text("utf-8-sig").encode()
compile(files["trial.py"],"trial.py","exec")
config=dict(v23c_sha=m["v23c_sha"],arms=[0,-15,15,30,60],days=14,checkpoint_hour=3,
            files={k:sha256(v).hexdigest() for k,v in files.items()})
files["manifest.json"]=json.dumps(config,sort_keys=True,indent=2).encode()
buf=BytesIO()
with ZipFile(buf,"w") as out:
    for k,data in sorted(files.items()):
        out.writestr(ZipInfo(k),data)
new=lzma.compress(buf.getvalue())
c[0].source="""# T14.2 · So sánh lịch từ cùng trạng thái
Kaggle CPU, Internet bật để cài Python 3.12 và thư viện. Không cần dataset. Hai tiến trình, mỗi tiến trình tách nhánh tuần tự. Mỗi sáng từ thứ Hai đến thứ Sáu, chụp trạng thái lúc 03h, chỉ thay lịch trước 06h của ngày đó. Sau đó trở lại v23c và theo dõi đủ 48 giờ. Đối chiếu nhánh 0 với quỹ đạo gốc vào đầu mỗi tuần.

Đầu ra t142_results.zip. Để tiếp tục, gắn đầu ra cũ có cùng manifest. Mỗi nhánh lưu riêng và kiểm tra checksum."""
c[1].source=c[1].source.replace("RUN_K1 = True\n","").replace("t14-","t142-")
c[2].source=c[2].source.replace(sha256(blob).hexdigest(),sha256(new).hexdigest()).replace(base64.b85encode(blob).decode(),base64.b85encode(new).decode())
c[2].source=c[2].source.split('print("Đã xác minh')[0]+'print("Đã xác minh gói T14.2.")'
c.append(nb.v4.new_code_cell('''out=output/"t142"
out.mkdir(exist_ok=True)
identity=(workspace/"manifest.json").read_bytes()
if (out/"manifest.json").exists() and (out/"manifest.json").read_bytes()!=identity:
    raise ValueError("Đầu ra khác phiên bản, cần phiên mới.")
(out/"manifest.json").write_bytes(identity)
def restore(names,read):
    if "manifest.json" not in names or read("manifest.json")!=identity:
        return
    for name in names:
        sig=Path(name).stem+".sha256"
        if name.endswith(".npz") and Path(name).name==name and sig in names:
            data=read(name)
            if sha256(data).hexdigest()==read(sig).decode():
                (out/name).write_bytes(data)
                (out/sig).write_bytes(read(sig))
for path in inputs.rglob("t142/manifest.json"):
    restore({f.name for f in path.parent.iterdir()},lambda k:(path.parent/k).read_bytes())
for path in inputs.rglob("t142_results.zip"):
    with ZipFile(path) as z:
        restore(set(z.namelist()),z.read)
print("Số tệp có thể dùng lại",len(list(out.glob("*.npz"))))'''))
c.append(nb.v4.new_markdown_cell("""## So sánh ghép cặp và kiểm tra tuần hai
Dữ liệu tuần đầu dùng để ước lượng lợi ích mỗi hành động từ năm trạng thái gần nhất. Chỉ chọn điều chỉnh khi lợi ích dự đoán lớn hơn 0,1% chi phí ngày. Tuần hai chạy lại khép kín, quyết định từ trạng thái mới mỗi sáng. Đây là đối chứng học từ dữ liệu đầy đủ các hành động. Chưa huấn luyện RL."""))
c.append(nb.v4.new_code_cell('''assert WORKERS in (1,2)
try:
    subprocess.run([python,"-B","-u","trial.py",str(WORKERS)],cwd=workspace,env=env,
                   check=True,timeout=max(1,deadline-time.time()))
finally:
    shutil.make_archive(str(output/"t142_results"),"zip",out)
import pandas as pd
from IPython.display import display
paired=pd.read_csv(out/"paired.csv")
live=pd.read_csv(out/"live.csv")
display(paired.groupby(["week","case","arm"])[["delta24","delta_next","delta48"]].mean())
display(live)
s=live.groupby("mode").score.mean()
print(f"Mức giảm điểm tuần hai {100*(1-s.live/s.base):.4f}%")
print("Đã lưu",output/"t142_results.zip")'''))
book.cells=c
for i,cell in enumerate(c):
    cell.id=f"t142-{i}"
    if cell.cell_type=="code":
        compile(cell.source,cell.id,"exec")
nb.validate(book)
dest=BOOKS/"t14_2_counterfactual_cpu.ipynb"
nb.write(book,dest)
print("Đã tạo",dest,dest.stat().st_size)
