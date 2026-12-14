"""Kiểm tra bản giải nén bằng quan sát giả, không nạp simulator."""
import base64
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd

root=Path(__file__).resolve().parent
book=json.loads((root/"t12_p1_cpu.ipynb").read_bytes())
cells=["".join(c["source"]) for c in book["cells"]]
tmp=TemporaryDirectory()
workspace=Path(tmp.name)
output=workspace/"output"
output.mkdir()
exec(cells[2])
sys.path.insert(0,str(workspace))
from p1_policy import P1Policy, SubmissionPolicy
from p1_run import JOBS, summarize
assert list(map(list,JOBS))==manifest["jobs"]
assert '"p1_run.py"' in cells[4] and 'p0.py' not in cells[4]
for f in workspace.rglob("*.py"):
    compile(f.read_bytes(),str(f),"exec")
for name in ("p1_run.py","p1_policy.py"):
    assert (workspace/name).read_bytes()==(root/name).read_bytes()
names=["VAV_5","VAV_51","VAV_90"]
fields=[k+"_zone_air_temperature_sensor" for k in names]+[
    "comfort_mode_now","num_occupants","hod_sin_000","hod_cos_000","dow_sin_000","dow_cos_000",
    "outside_air_temperature_sensor","hws_supply_water_temperature_sensor"]
meta=dict(n_continuous_action=14,n_discrete_action=3,observation_field_names=fields,
          zone_action_indices={k:{"supply_air_damper_percentage_command":i,
                                   "reheat_valve_percentage_command":i+3} for i,k in enumerate(names)},
          ahu_zone_assignments={"ahu_1":names[:2],"ahu_2":names[2:]},temp_indices=[6,7],
          pressure_indices=[8,9,10],recirculation_indices=[11,12],water_indices=[13],
          comfort_temp_window=(294.,298.))

def obs(slot,temps,day=1):
    h=slot*np.pi/144
    d=day*2*np.pi/7
    return np.array([*temps,float(72<=slot<228),0,np.sin(h),np.cos(h),np.sin(d),np.cos(d),270.,340.])

def action(p,x):
    act=p.get_action(x)
    assert not p.stats.get("guarded_steps") and not p.sense_dead
    return tuple(act[k].tobytes() for k in ("continuous_action","discrete_action"))

base,off,on=[cls(meta) for cls in (SubmissionPolicy,P1Policy,P1Policy)]
off.ENABLED=False
diff=0
for i in range(576):
    slot=i%288
    temps=[290.,290. if slot<=75 else 295.,295.]
    x=obs(slot,temps,1+i//288)
    raw=action(base,x)
    assert raw==action(off,x)
    alt=action(on,x)
    if i<288:
        assert raw==alt
    if i==78:
        np.testing.assert_array_equal(on.reserve,[2,1,0])
    diff+=raw!=alt
assert diff>0
on.reset()
assert on.k==0 and not on.reserve.any() and not on.used.any() and not on.early.any()
fresh=SubmissionPolicy(meta)
for i in range(72):
    x=obs(i,[290.,291.,292.])
    assert action(on,x)==action(fresh,x)
print("Tắt P1 khớp từng byte 576 bước. Sau reset khớp 72 bước. Có lịch sử đổi lệnh",diff,"bước.")
p=P1Policy(meta)
for i in range(73,79):
    action(p,obs(i,[295.,290. if i<=75 else 295.,290.]))
np.testing.assert_array_equal(p.reserve,[0,1,2])
# Buổi kế tiếp đủ ấm phải xóa cả hai mức.
for i in range(73,79):
    action(p,obs(i,[295.]*3,2))
assert not p.reserve.any()
p.reset()
for i in range(75,79):
    action(p,obs(i,[290.]*3))
assert not p.reserve.any()
# Đặt ba phòng ở cùng nhiệt độ để tách riêng tác động của dự phòng.
p=P1Policy(meta)
p.reserve[:]=[2,1,0]
p.seen=temps=np.array([290.,290.,290.])
early=[]
for i in range(55,72):
    low,high,now,engaged=p._targets(obs(i,temps),temps,i/12,2)
    if p._early_only:
        early.append(p.used.copy())
        other=p._dispatch(np.array([2]),temps[2:],low[2:],high[2:],np.zeros(1),
                          temps[2:],270.,340.,np.ones(1),engaged)
        assert not other["run"]
    if i==65:
        assert low[0]>low[1]>low[2]
np.testing.assert_array_equal(np.sum(np.array(early)>0,axis=0),[2,1,0])
print("Đạt kiểm tra 0/1/2 bước, hoán đổi phòng, thiếu lịch sử và AHU khác.")
# Dữ liệu giả để kiểm tra dấu, số lượng và mốc đo của bảng hiệu.
for seed,arm in JOBS:
    t=pd.date_range("2023-02-19 06:05",periods=2016,freq="5min")
    value={"p1":1.,"v23c":2.,"a":3.}[arm]
    pd.DataFrame(dict(measured=t,score=value,comfort=value,energy=0.,carbon=0.)).to_csv(
        output/f"toa_{seed}_{arm}.csv.gz",index=False)
    pd.DataFrame(dict(step=np.repeat(np.arange(2016),43),room=np.tile(np.arange(43),2016),
        seed=seed,arm=arm,cold_k=1.,valve_full=1,comfort=value/43,early_only=0,used=0)).to_csv(
        output/f"phong_{seed}_{arm}.csv.gz",index=False)
summarize(output)
d=pd.read_csv(output/"doi_chung_tru_p1.csv")
assert len(d)==32
np.testing.assert_allclose(d.query("reference=='a' and start==6 and end==9").score,250000)
assert len(pd.read_csv(output/"phong_p1.csv"))==258
assert not any(k.startswith("smart_buildings") for k in sys.modules)
print("Đạt kiểm tra 6 lượt giả, 258 dòng tổng hợp phòng, 32 dòng chênh lệch.")
tmp.cleanup()
