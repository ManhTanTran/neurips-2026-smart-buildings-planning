"""Xây notebook suy luận T14.2, không gửi bài thi."""
import sys
from pathlib import Path
import inspect
from hashlib import sha256
import numpy as np
import nbformat as nb
import trial as t

ROOT=Path(__file__).resolve().parents[2]
DEST=ROOT/"kaggle_submission"/"t14_2_lead_candidate.ipynb"


def build(model):
    source=ROOT/"kaggle_submission/v23c_t6_g01_02.ipynb"
    assert sha256(source.read_bytes()).hexdigest()=="e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e"
    assert model["features"].shape==(30,8) and model["gain"].shape==(30,5)
    assert all(np.isfinite(v).all() for v in model.values())
    book=nb.read(source,as_version=4)
    book.cells[0].source="""# Smart Buildings · T14.2 · Ứng viên thử nghiệm
Kế thừa v23c và mã HBD của nmindui (Apache 2.0). Bảy ngày đầu dùng v23c. Sau đó, lúc 03h các ngày làm việc, chọn độ dịch thời gian khởi động từ năm trạng thái tương tự. Giữ nguyên giới hạn và biên nhiệt. Dữ liệu huấn luyện nhúng trong notebook, chạy CPU ngoại tuyến cùng dữ liệu cuộc thi."""
    s=book.cells[2].source
    mark=" * self.lead_scale,"
    assert s.count(mark)==1
    book.cells[2].source=s.replace(mark," * self.lead_scale + getattr(self, 'delta_min', 0) / 60.,")
    feature=inspect.getsource(t.Sim.features)
    feature="    def _lead_features(self, obs):\n        p=self\n        obs=np.asarray(obs,dtype=float).reshape(-1)\n"+feature[feature.index("        temps="):]
    text="ARMS = "+repr(t.ARMS)+"\n"
    text+="MODEL = {"+",".join(repr(k)+": np.array("+repr(v.tolist())+")" for k,v in model.items())+"}\n"
    text+=inspect.getsource(t.choose)
    text+="""

V23c = SubmissionPolicy

class SubmissionPolicy(V23c):
    def reset(self):
        super().reset()
        self.delta_min=0

"""+feature+"""
    def _lead_decision(self, obs):
        hour, dow=self._clock(np.asarray(obs,dtype=float).reshape(-1))
        minute=int(round(hour*60)) % 1440
        if self.k<2016 or not 180<=minute<360 or dow is None or dow>=5:
            return 0
        if minute==180:
            return choose(MODEL,self._lead_features(obs))
        return self.delta_min

    def get_action(self, obs):
        try:
            self.delta_min=self._lead_decision(obs)
        except (ValueError, TypeError, IndexError, ArithmeticError, AssertionError):
            self.delta_min=0
        return super().get_action(obs)
"""
    cell=nb.v4.new_code_cell(text)
    if book.nbformat_minor<5:
        cell.pop("id",None)
    book.cells.insert(9,cell)
    for c in book.cells:
        if c.cell_type=="code":
            c.outputs=[]
            c.execution_count=None
            compile(c.source,"cell","exec")
    nb.validate(book)
    ns={}
    code="\n".join(c.source for c in book.cells[2:10]).replace("from kaggle_evaluation import smart_buildings_inference_server","").replace(", smart_buildings_inference_server.Policy","")
    exec(code,ns)
    p=object.__new__(ns["SubmissionPolicy"])
    p.k=2016
    for x in model["features"]:
        p._lead_features=lambda obs:x
        p._clock=lambda obs:(3.,1)
        p.delta_min=p._lead_decision([])
        assert p.delta_min==t.choose(model,x)
        p._clock=lambda obs:(5.75,1)
        assert p._lead_decision([])==p.delta_min
        p._clock=lambda obs:(6.,1)
        assert p._lead_decision([])==0
    return book,ns


if __name__=="__main__":
    out=ROOT.parent/"T14-2-kaggle"/sys.argv[1]/"verified"
    model=t.read(out/"model.npz")
    book,ns=build(model)
    for i in range(len(t.PLAN)):
        d=t.read(out/f"{t.tag(i)}_live.npz")
        assert [ns["choose"](ns["MODEL"],x) for x in d["features"][5:]]==d["decisions"].tolist()
    nb.write(book,DEST)
    print("Đã đối chiếu 30 lựa chọn trên đặc trưng tuần hai và tạo",DEST)

