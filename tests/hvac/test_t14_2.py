"""Kiểm thử ngoại tuyến T14.2 với dữ liệu giả."""
import base64
import json
from io import BytesIO
import lzma
import zipfile
from hashlib import sha256
from pathlib import Path
import numpy as np
import pytest
from research.t14_2 import trial as t


def test_package():
    book=json.loads((Path(t.__file__).resolve().parents[2]/"notebooks/t14_2_counterfactual_cpu.ipynb").read_bytes())
    src="".join(book["cells"][2]["source"])
    payload=base64.b85decode(src.split("'''")[1])
    assert sha256(payload).hexdigest()==src.split('"')[1]
    with zipfile.ZipFile(BytesIO(lzma.decompress(payload))) as z:
        m=json.loads(z.read("manifest.json"))
        for k,v in m["files"].items():
            assert sha256(z.read(k)).hexdigest()==v
        assert z.read("trial.py").decode()==Path(t.__file__).read_text("utf-8-sig")
    assert len(t.STARTS)==10 and all(k%288==252 and k+576<2*t.WEEK for k in t.STARTS)


def test_decision():
    x=np.ones(8)
    train=dict(features=np.ones((6,8)),gain=np.zeros((6,5)))
    assert t.choose(train,x)==0
    train["gain"][:,2]=.0009
    assert t.choose(train,x)==0
    train["gain"][:,3]=.04
    assert t.choose(train,x)==30


def test_report(tmp_path,monkeypatch):
    monkeypatch.setattr(t,"PLAN",[("case",11)])
    base=dict(values=np.ones((2*t.WEEK,len(t.FIELDS))),features=np.zeros((10,8)))
    base.update({k:np.arange(2*t.WEEK) for k in ("obs","commands","occupancy")})
    key=t.tag(0)
    t.save(tmp_path/f"{key}_base.npz",**base)
    for j,s in enumerate(t.STARTS):
        for a in t.ARMS:
            part={k:v[s:s+576].copy() for k,v in base.items() if k!="features"}
            if a==(30 if j<5 else 60):
                part["values"][:288,0]=.97
                part["values"][288:,0]=1.1
            t.save(tmp_path/f"{key}_{s}_{a}.npz",start=s,offset=a,**part)
    t.report(tmp_path)
    model=t.read(tmp_path/"model.npz")
    assert len(model["gain"])==5
    assert t.choose(model,np.zeros(8))==30
    path=tmp_path/f"{key}_{t.STARTS[0]}_0.npz"
    broken=t.read(path)
    broken["obs"][0]+=1
    t.save(path,**broken)
    with pytest.raises(AssertionError):
        t.report(tmp_path)
