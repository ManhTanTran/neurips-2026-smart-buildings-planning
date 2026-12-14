"""Xuất đúng biến thể early15 của T14.1, giữ giao diện nộp v23c."""
import base64
import json
from hashlib import sha256
from io import BytesIO
import lzma
from pathlib import Path
from zipfile import ZipFile
import nbformat as nb
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
src=ROOT/"kaggle_submission/v23c_t6_g01_02.ipynb"
assert sha256(src.read_bytes()).hexdigest()=="e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e"
experiment=(ROOT/"notebooks/t14_1_lead_cpu.ipynb").read_bytes()
assert sha256(experiment).hexdigest()=="a78f731987773abd9c69ff7c41701e5d488a5b2c4a70ab61ee887209423ad416"
raw=base64.b85decode("".join(json.loads(experiment)["cells"][2]["source"]).split("'''")[1])
z=ZipFile(BytesIO(lzma.decompress(raw)))
book=nb.read(src,as_version=4)
book.cells[0].source="""# Smart Buildings 2026 · T14.1 · Khởi động sớm 15 phút
Thử nghiệm từ v23c g01-02. Cộng 15 phút sau hệ số thích nghi, trước giới hạn của v23c. Không dùng RL. Gắn dữ liệu cuộc thi, chọn CPU và tắt Internet khi nộp. Kế thừa mã HBD của nmindui theo Apache 2.0."""
s=book.cells[2].source
mark=" * self.lead_scale,"
assert s.count(mark)==1
book.cells[2].source=s.replace(mark," * self.lead_scale + 15 / 60.,")
for cell in book.cells:
    if cell.cell_type=="code":
        cell.outputs=[]
        cell.execution_count=None
        compile(cell.source,"cell","exec")
nb.validate(book)
ns={}
exec(z.read("adapter.py"),ns)
exec(z.read("modified.py").decode().replace("from adapter import adjust",""),ns)
ref=ns["make_policy"](ns["SubmissionPolicy"],"early15")
out={}
code="\n".join(c.source for c in book.cells[2:9]).replace("from kaggle_evaluation import smart_buildings_inference_server","").replace(", smart_buildings_inference_server.Policy","")
exec(code,out)
def target(cls,scale,gap,minutes,day):
    p=object.__new__(cls)
    vars(p).update(nz=2, noise=np.zeros(2), now_col=0, count_col=1, comfort=(293.,297.),
                   day_start=6,day_end=18,morning_checked=True,PREFLUSH_ENABLED=False,
                   seen=np.array([293.+p.BASE_MARGIN-gap,297.-p.BASE_MARGIN+gap]),lead_scale=scale)
    return p._targets(np.zeros(2),p.seen,6-minutes/60,day)
n=0
for scale in (.5,1,1.3,2,4):
    for gap in (0.,1.,4.,10.,20.):
        for minutes in range(5,211,5):
            for day in (1,6):
                args=scale,gap,minutes,day
                for a,b in zip(target(ref,*args),target(out["SubmissionPolicy"],*args)):
                    np.testing.assert_array_equal(a,b)
                n+=1
dest=src.with_name("t14_1_v23c_early15.ipynb")
nb.write(book,dest)
print("Đã khớp",n,"trường hợp xác định mục tiêu.",dest)

