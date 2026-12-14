"""Kiểm tra notebook T14.1 ngoại tuyến, không gọi simulator."""
import base64
from hashlib import sha256
from io import BytesIO
import json
import lzma
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import pytest
import sys
import types

ROOT = Path(__file__).resolve().parents[2]
book = json.loads((ROOT/"notebooks/t14_1_lead_cpu.ipynb").read_bytes())
source = "".join(book["cells"][2]["source"])
raw = base64.b85decode(source.split("'''")[1])
bundle = ZipFile(BytesIO(lzma.decompress(raw)))


def test_archive():
    assert sha256(raw).hexdigest() == source.split('"')[1]
    manifest = json.loads(bundle.read("manifest.json"))
    for k,v in manifest["files"].items():
        assert sha256(bundle.read(k)).hexdigest() == v
    assert len(manifest["jobs"]) == 30
    assert sum(j[-1] for j in manifest["jobs"]) == 51840
    assert {j[3] for j in manifest["jobs"] if j[0]=="K1"} == {"base","late15","early15","early30"}


@pytest.mark.parametrize("scale,gap",[(.5,0.),(1.3,4.),(4.,10.)])
def test_lead(monkeypatch,scale,gap):
    mod = types.ModuleType("adapter")
    exec(bundle.read("adapter.py"),vars(mod))
    monkeypatch.setitem(sys.modules,"adapter",mod)
    original, changed = {}, {}
    exec(bundle.read("controller.py"),original)
    exec(bundle.read("modified.py"),changed)
    def probe(arm):
        cls = original["SubmissionPolicy"] if arm is None else mod.make_policy(changed["SubmissionPolicy"],arm)
        p = object.__new__(cls)
        vars(p).update(nz=2, noise=np.zeros(2), now_col=0, count_col=1, comfort=(293.,297.),
                       day_start=6,day_end=18,morning_checked=True,PREFLUSH_ENABLED=False,
                       seen=np.full(2,293.+p.BASE_MARGIN-gap),lead_scale=scale)
        return p
    for wait in (5,25,30,35,45,60,80,90,115,175,180,185):
        def call(p):
            return p._targets(np.zeros(2),p.seen,6-wait/60,2)
        a,b = call(probe(None)),call(probe("zero"))
        for x,y in zip(a,b):
            np.testing.assert_array_equal(x,y)
        for arm,offset in mod.OFFSETS.items():
            p=probe(arm)
            _,_,_,active=call(p)
            expected=np.clip((p.LEAD_BASE_HOURS+p.LEAD_HOURS_PER_K*gap)*scale+offset/60,p.LEAD_MIN_HOURS,p.LEAD_MAX_HOURS)
            assert p.t14[3] == pytest.approx(expected*60)
            assert active == (wait/60<=expected)
            assert p.lead_scale==scale
            assert not p._targets(np.zeros(2),p.seen,5.,6)[3]
