"""Đóng gói P1 từ bản đã chấm và kiểm tra ngoại tuyến bằng cảm biến giả."""
import base64
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from zipfile import ZipFile

import nbformat as nb
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "kaggle_submission/v23c_t6_g01_02.ipynb"
OUT = HERE.parents[1] / "experiments/hvac/notebooks/t12_p1_v23c.ipynb"
TEST = HERE / "t12_p1_cpu.ipynb"


def verified(path, digest):
    data = path.read_bytes()
    assert sha256(data).hexdigest() == digest
    return nb.reads(data.decode(), as_version=4)


def build():
    book = verified(SOURCE, "e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e")
    test = verified(TEST, "3ba2e24229da1d7d02a46c30285d3ac8902842a407cddad0ac0c9dfc1cbf367c")
    blob = base64.b85decode(test.cells[2].source.split('"""')[1])
    with ZipFile(io.BytesIO(lzma.decompress(blob))) as z:
        baseline = z.read("controller.py")
        policy = z.read("p1_policy.py")
    manifest = json.loads((Path(__file__).resolve().parents[2] / "experiments/T12-P1/results/p1_manifest.json").read_bytes())
    for name, data in [("controller.py",baseline), ("p1_policy.py",policy)]:
        assert sha256(data).hexdigest() == manifest["files"][name]
    book.cells[0].source = """# Smart Buildings 2026 · T12 P1

Bản nộp thử phát triển từ v23c của T6. Dùng lịch sử cảm biến của từng phòng trong cùng kịch bản để bổ sung tối đa hai bước dự phòng hồi nhiệt. Trạng thái được xóa khi bắt đầu kịch bản mới.

Giữ nguyên mã HBD của nmindui và thông tin giấy phép Apache 2.0 ở cuối notebook."""
    src = policy.decode().replace("from controller import SubmissionPolicy", "").strip()
    added = nb.v4.new_code_cell(src + "\n\n\nSubmissionPolicy = P1Policy\n")
    added.id = "t12-p1-policy"
    book.cells.insert(9,added)
    for i,c in enumerate(book.cells):
        if book.nbformat_minor < 5:
            c.pop("id",None)
        if c.cell_type=="code":
            c.outputs=[]
            c.execution_count=None
            compile(c.source,f"cell{i}","exec")
    nb.validate(book)
    payload=nb.writes(book).encode()
    check(nb.reads(payload.decode(),as_version=4),baseline,policy)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(payload)
    print("Đã tạo",OUT,"· SHA-256",sha256(OUT.read_bytes()).hexdigest())


def check(book,baseline,policy):
    # Giao diện giả ghi nhận lớp chuyển cho máy chủ, không khởi động simulator.
    calls=[]
    class Server:
        def __init__(self,cls):
            self.cls=cls

        def run(self,competition_data_folder):
            calls.append((self.cls,competition_data_folder))

    fake=ModuleType("kaggle_evaluation")
    fake.smart_buildings_inference_server=SimpleNamespace(Policy=type("Policy",(),{}),
                                                         SmartBuildingsInferenceServer=Server)
    sys.modules["kaggle_evaluation"]=fake
    env={"DATA_ROOT":Path("/fake"),"__name__":"__main__"}
    for cell in book.cells[2:]:
        if cell.cell_type=="code":
            exec(cell.source,env)
    assert calls==[(env["P1Policy"],"/fake/")]
    original=ModuleType("controller")
    exec(baseline,original.__dict__)
    sys.modules["controller"]=original
    ref={}
    exec(policy,ref)
    # Tái sử dụng đúng bộ quan sát giả của phép thử P1.
    fixtures=(HERE/"verify_p1.py").read_text(encoding="utf-8")
    ctx={"np":np}
    exec(fixtures[fixtures.index('names=["VAV_'):fixtures.index("base,off,on=")],ctx)
    candidate=calls[0][0](ctx["meta"])
    expected=ref["P1Policy"](ctx["meta"])
    for scenario in range(2):
        candidate.reset()
        expected.reset()
        assert not candidate.reserve.any()
        for i in range(576):
            slot=i%288
            temps=[290.,290. if slot<=75 else 295.,295.]
            if scenario:
                temps.reverse()
            x=ctx["obs"](slot,temps,1+i//288)
            assert ctx["action"](candidate,x)==ctx["action"](expected,x)
            np.testing.assert_array_equal(candidate.reserve,expected.reserve)
        assert candidate.reserve.max()==2
    print("Đạt kiểm tra máy chủ giả và 1.152 bước khớp lệnh từng byte với bản P1 đã chấm.")


if __name__=="__main__":
    build()

