"""Ghép T11 1,5 K vào H2 và kiểm thử bằng quan sát giả."""
import argparse
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import nbformat
import numpy as np

from research.t10_k2.hybrids import policies
from tools.build_v23d_h2 import ROOT, digest, encode, observations, verify


def build(source):
    h2 = ROOT / "kaggle_submission/v23d_h2_locked.ipynb"
    assert digest(h2.read_bytes()) == "229ad7afcffc78a43970323f9d93d8ddb4bde869d90e09a22272bfec6669d59a"
    assert digest(source.read_bytes()) == "f95a851a9a762a7c2efa0e226e5133bce73166de7d0910b715c92e666ac0cc03"
    book = nbformat.read(h2, 4)
    t11 = nbformat.read(source, 4)
    book.cells[0].source = """# Smart Buildings 2026 · v23d H2 + T11 1,5 K

H2 dùng bộ ấm v23c và bộ lạnh T10, chuyển theo nhiệt độ ngoài trời trung bình mũ 24 giờ quanh −5 °C với vùng trễ 4 K.

Từ 13 giờ đến trước 19 giờ, thứ Hai đến thứ Năm, T11 nới biên nóng thêm 1,5 K cho phòng được nhận diện trống và đang nhận gió lạnh, khi tòa còn ít nhất 5 người.

Gắn dữ liệu cuộc thi NeurIPS 2026 Smart Buildings, chọn CPU và tắt Internet. Ô mã cuối khởi động máy chủ suy luận.

Nguồn HBD của [nmindui](https://www.kaggle.com/code/nmindui/smartbuildingbynmindui) theo Apache 2.0. Ý tưởng chuyển bộ theo thời tiết tham khảo notebook của une-vie-à-viber."""
    entry = book.cells[16]
    # V24 chọn bộ trước khi T11 xử lý phòng trống. Hai lớp dùng chung V6Policy.
    entry.source = entry.source.replace("V24Policy, smart_buildings", "V24Policy, T11OccupancyPolicy, smart_buildings")
    entry.source = entry.source.rstrip() + "\n\n    def _targets" + t11.cells[16].source.split("    def _targets", 1)[1]
    book.cells.insert(16, nbformat.v4.new_code_cell(t11.cells[15].source, id="t11-occupancy"))
    payload = (nbformat.writes(book) + "\n").encode()
    book = nbformat.reads(payload.decode(), 4)
    nbformat.validate(book)
    with ZipFile(ROOT / "t10_k2p1h_input.zip") as archive:
        plan = json.loads(archive.read("t10_k2p1h_manifest.json"))
        files = {name: archive.read(name) for name in plan["files"]}
    lock = json.loads((ROOT / "reports/tracks/t10_k2p1.json").read_bytes())["selected"]
    code = {n: digest(v) for n,v in files.items() if n.endswith((".py", ".proto"))}
    assert digest(encode(code)) == lock["code_sha256"]
    assert digest(encode(plan["hybrids"]["H2"])) == lock["params_sha256"]
    for name in code:
        if name.startswith("hvac/") or name == "research/t10_k2/hybrids.py":
            assert files[name] == (ROOT / name).read_bytes()
    check_t11(book, plan)
    verify(book, plan, files)
    path = h2.with_name("t11_v23d_1p5k.ipynb")
    path.write_bytes(payload)
    print("SHA-256 notebook", digest(payload))


def check_t11(book, plan):
    scope = {}
    server = SimpleNamespace(Policy=object)
    with patch.dict(sys.modules, kaggle_evaluation=SimpleNamespace(smart_buildings_inference_server=server)):
        for cell in book.cells[2:-2]:
            exec(cell.source, scope)
    cls = scope["SubmissionPolicy"]
    reference = policies(plan["hybrids"], object)["H2"]
    meta, rows = observations(np.repeat([301., 240., 303.], 672))
    candidate, base = cls(meta), reference(meta)
    for row in rows:
        expected = base.get_action(row)
        actual = candidate.get_action(row)
        assert not candidate.relaxed.any() and candidate.regime == base.regime
        for key, value in expected.items():
            assert value.dtype == actual[key].dtype and value.shape == actual[key].shape
            assert value.tobytes() == actual[key].tobytes()
    assert candidate.regime_switches == 2
    assert not any(p.stats.get("guarded_steps") for p in (candidate, base))
    print("Khớp H2 qua 2.016 bước chưa nới biên, gồm hai lần chuyển bộ.")

    # Giả lập một phòng vừa được nhận diện trống, giữ các phòng khác có người.
    for outdoor in (250., 304.):
        for day, hour, people, eligible in [(0, 13, 5, True), (3, 18, 6, True), (4, 14, 6, False),
                                             (None, 14, 6, False), (1, 14, 4, False),
                                             (2, 12, 6, False), (2, 19, 6, False)]:
            p = cls(meta)
            row = rows[0].copy()
            row[:10] = 301.
            row[10:14] = [outdoor, outdoor, 1, people]
            p.get_action(row)
            p.samples = [1.] * 12
            p.partial[0] = p._capacity()
            p._targets(row, row[:10], hour, day)
            group = p.members[0]
            high = np.full(5, 297.)
            p.debug[2][:] = 297.
            p._dispatch(group, row[group], np.full(5, 294.), high, np.full(5, 900.),
                        row[group], outdoor, 330., np.full(5, 2.), True)
            assert p.relaxed.tolist() == [eligible] + [False] * 9
            assert p.debug[2].tolist() == [298.5 if eligible else 297.] + [297.] * 9
    print("Đạt 14 kiểm tra nới biên theo phòng, giờ, thứ và số người ở cả hai bộ.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    build(parser.parse_args().source)
