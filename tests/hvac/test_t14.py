"""Kiểm thử T14 không nạp simulator."""
import base64
from hashlib import sha256
from io import BytesIO
import json
import lzma
from pathlib import Path
import sys
import re
from zipfile import ZipFile

import nbformat
import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[2]/"research/t14"
sys.path.insert(0, str(HERE))
from adapter import make_policy
from build import TARGET, controllers
from metrics import FIELDS, jobs, compare, name


def test_package():
    book = nbformat.read(TARGET, as_version=4)
    nbformat.validate(book)
    for cell in book.cells:
        if cell.cell_type == "code":
            compile(cell.source, "cell", "exec")
    src = book.cells[2].source
    raw = base64.b85decode(src.split("'''")[1])
    assert sha256(raw).hexdigest() == src.split('"')[1]
    z = ZipFile(BytesIO(lzma.decompress(raw)))
    manifest = json.loads(z.read("manifest.json"))
    for path, digest in manifest["files"].items():
        assert sha256(z.read(path)).hexdigest() == digest
    for path in ("runner.py", "adapter.py", "metrics.py"):
        assert z.read(path).decode() == (HERE/path).read_text("utf-8-sig")
    assert tuple(z.read(k).decode() for k in ("controller.py","modified.py")) == controllers()
    plan = jobs("K0")+jobs("K1")
    assert list(map(tuple, manifest["jobs"])) == plan
    assert len(set(map(name,plan))) == 36
    assert sum(j[-1] for j in jobs("K1")) == 60480
    for _, case, seed, _, _ in plan:
        root = f"starter-kit/smart_buildings/training_scenarios/{case}_{seed}/"
        gin = z.read(root+"config.gin").decode()
        assert f"seed = {seed}" in gin and ":/" not in gin
        paths = re.findall(r"""(?:weather_csv_path|floor_plan_filepath|zone_map_filepath) = ["']([^"']+)["']""", gin)
        assert len(paths) == 3
        for relative in paths:
            assert z.read("starter-kit/"+relative)
        assert "starter-kit/smart_buildings/weather/csv/"+case.split("/")[1].split("_")[0]+".csv" in z.namelist()
        for k in ("floor_plan.npy","zone_map.npy","config.yaml"):
            assert root+k in z.namelist()


def targets(arm, present=3, now=1):
    ns = {}
    exec(controllers()[int(arm!="base")], ns)
    cls = ns["SubmissionPolicy"]
    if arm != "base":
        cls = make_policy(cls, arm)
    p = object.__new__(cls)
    vars(p).update(nz=3, noise=np.array([.08,.5,0.]), now_col=0, count_col=1,
                   comfort=(293.,297.), day_start=6, day_end=18, morning_checked=True,
                   OCC_ENABLED=True, sense_dead=False, day_off=False, leaving=True,
                   released=np.array([False,False,True]), stats={"released_zone_steps":0},
                   seen=np.full(3,295.), PREFLUSH_ENABLED=False, lead_scale=1.)
    low, high, *_ = p._targets(np.array([now,present]), p.seen, 12, 1)
    return low, high, getattr(p, "t14", None)


def test_hook():
    low, high, _ = targets("base")
    np.testing.assert_array_equal(targets("zero")[:2], (low,high))
    for side in ("heat","cool"):
        for direction, sign in (("plus",1),("minus",-1)):
            a,b,row = targets(side+"_"+direction)
            assert row[1] == 2
            delta = np.array([a-low, high-b])
            i = int(side=="cool")
            np.testing.assert_allclose(delta[i,0], sign*.1)
            np.testing.assert_array_equal(delta[1-i], 0)
            np.testing.assert_array_equal(delta[:,2], 0)
            if sign==1:
                assert row[-1] == .5
    assert targets("heat_plus",0)[2] is None
    assert targets("cool_plus",0,0)[2] is None


def fake(folder, job, mismatch=False):
    n = job[-1]
    x = {k:np.zeros(n) for k in (*FIELDS,"clip","dh","dc","zones_active")}
    score = np.ones(n)*(.99 if job[3]=="heat_plus" else 1.)
    x.update(score=score, energy=score, eligible=np.ones(n), states=np.zeros(n),
             commands=np.full(n,int(mismatch)), run_id="test", job=json.dumps(job),
             initial_sha="a", people_sha="b", occupancy_sha="c", zone_names=["VAV_1"],
             hot=np.zeros((n,1)),cold=np.zeros((n,1)), hour=np.arange(n)%288/12,
             rate=1,init_s=1,rss_mb=1,seconds=1)
    file = folder/(name(job)+".npz")
    np.savez_compressed(file,**x)
    file.with_suffix(".sha256").write_text(sha256(file.read_bytes()).hexdigest())


def test_reports(tmp_path):
    for phase in ("K0","K1"):
        for job in jobs(phase):
            fake(tmp_path,job)
        compare(tmp_path,jobs(phase),"test")
    read = lambda k: pd.read_csv(tmp_path/f"K1_{k}.csv")
    assert len(read("ca"))==30 and len(read("gio"))==720
    assert len(read("hieu_ung"))==24 and read("sang_loc").qua_05.sum()==3
    fake(tmp_path,jobs("K0")[1],True)
    with pytest.raises(AssertionError):
        compare(tmp_path,jobs("K0"),"test")
    (tmp_path/(name(jobs("K0")[1])+".sha256")).write_text("sai")
    with pytest.raises(ValueError,match="checksum"):
        compare(tmp_path,jobs("K0"),"test")

