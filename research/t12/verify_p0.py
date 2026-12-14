"""Kiểm tra gói giải nén và tín hiệu giả, không nhập simulator."""
import base64
from hashlib import sha256
from types import SimpleNamespace as NS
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

assert sys.version_info[:2] == (3,12)
folder = Path(__file__).resolve().parent
book = json.loads((folder / "t12_p0_cpu.ipynb").read_bytes())
cells = ["".join(c["source"]) for c in book["cells"]]
tmp = TemporaryDirectory()
workspace = Path(tmp.name)
output = workspace / "output"
output.mkdir()
exec(cells[2])
sys.path.insert(0, str(workspace))
import p0
import diagnose

assert p0.ROOT == workspace
assert (workspace / "p0.py").read_bytes() == (folder / "p0.py").read_bytes()
for f in workspace.rglob("*.py"):
    compile(f.read_bytes(), str(f), "exec")
arms = diagnose.policies()
for group, names in diagnose.GROUPS.items():
    for name in names:
        assert getattr(arms["a"],name) == getattr(arms["v6" if group=="a" else "v23c"],name)
assert arms["a"].ELECTRIC_WEIGHT == arms["v23c"].ELECTRIC_WEIGHT
assert len(manifest["baseline"]) == 4
rooms = [f"room_{i}" for i in range(1,44)]
ids = [r.replace("room_", "VAV_") for r in rooms]


class Device:
    reheat_valve_command = reheat_valve_setting = 1.
    damper_setting = .7
    max_air_flow_rate = supply_air_flow_ratio = 1.
    air_handler = NS(device_id=lambda:"AHU_1")

    def __init__(self, name):
        self.name = name

    def device_id(self):
        return self.name

    def compute_reheat_energy_rate(self, supply_air_temp, input_water_temp):
        return 120.


class Fixture:
    _coupled_vavs = ids
    hvac = NS(vavs={v:Device(v) for v in ids}, get_zones_for_vav=lambda v:[v.replace("VAV_", "room_")])

    def execute_step_sim(self):
        avg_temps = dict.fromkeys(rooms, 294.)
        zone_q_aggregate = dict.fromkeys(rooms, 310.)
        air_side_q = [-20.]*43
        air_side_supply_temp = [290.]*43
        total_reheat_w = 0.
        for vav in self.hvac.vavs.values():
            total_reheat_w += vav.compute_reheat_energy_rate(290., 340.)


fixture = Fixture()
rec = p0.Recorder()
rec.attach(fixture)
def vec(v):
    return np.full(43,v,dtype=float)
p = NS(sense_dead=False, stats={}, zones=ids, nz=43, lead_scale=1.,
       applied=[(vec(2),vec(290),vec(110),True,vec(291))],
       debug=(vec(293),vec(295),vec(299),vec(292)),
       _step_model=lambda *args:vec(294.5), _mode_load=lambda mode:vec(0))
labels = {r:NS(average_occupancy=float(i==0), zone_air_temperature=294. if i==0 else 300.,
               heating_setpoint_temperature=295., cooling_setpoint_temperature=299.,
               air_flow_rate=.3) for i,r in enumerate(rooms)}
action = dict(continuous_action=vec(0),discrete_action=np.array([0]))
for i in range(4):
    stamp = pd.Timestamp("2023-02-21 05:55")+pd.Timedelta(minutes=i*5)
    fixture.current_timestamp = stamp+pd.Timedelta(minutes=5)
    fixture.execute_step_sim()
    p.k = i+1
    rec(NS(building=NS(simulator=fixture)),p,stamp,action,NS(zone_reward_infos=labels),
        NS(total_occupancy=1, normalized_productivity_regret=-.2))
df = rec.frame()
assert len(df)==172 and (df.hvac_w==100).all() and (df.estimate_error_k==1).all()
assert df.forecast_error_k.iloc[0]==-.5 and df.forecast_error_k.iloc[1]==5.5
assert df.cold_k.iloc[0]==df.hot_k.iloc[1]==1 and df.comfort.iloc[0]==.12
assert df.valve_full.sum()==172 and df.measured.iloc[0].endswith("06:00:00")
for seed, arm in p0.JOBS:
    df.assign(seed=seed,arm=arm,comfort=df.comfort*(1 if arm=="v23c" else .5)).to_csv(
        output/f"p0_{seed}_{arm}.csv.gz",index=False)
p0.summarize(output)
delta = pd.read_csv(output/"v23c_tru_a.csv")
np.testing.assert_allclose(delta.query("room=='room_1' and start_min==360 and end_min==480").comfort_micro,
                           .24*1e6/2016)
assert len(pd.read_csv(output/"phong_0600.csv")) == 43*4
assert not any(k.startswith("smart_buildings") for k in sys.modules)
print("Đạt kiểm tra ngoại tuyến · 43 phòng, 4 bước giả, hai seed, ghép cặp v23c và a.")
tmp.cleanup()
