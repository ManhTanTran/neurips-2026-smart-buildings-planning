"""Sáu nhánh khóa trước khi xem kết quả dev, mỗi lượt chạy bằng tiến trình riêng."""
from pathlib import Path
import json,os,sys,hashlib
import numpy as np
import project
from policy import Margin,V23c,PARAMS
from lead import LeadPolicy
from risk import Risk

class Morning(Margin):
    late_offset=0.

class AD(Margin,LeadPolicy):
    def reset(self):
        super().reset()
        self.mode="early"

class ADB(Risk,AD):
    enabled=True

ARMS=("v23c","D1","AM","A","AD","ADB")
def make(arm,m,s=None):
    if arm=="v23c": p=V23c(m,s)
    elif arm=="A": p=LeadPolicy(m,s,"early")
    else: p={"D1":Margin,"AM":Morning,"AD":AD,"ADB":ADB}[arm](m,s,"D1")
    assert {k:getattr(p,k) for k in PARAMS}==PARAMS
    return p

def one(case,arm,folder):
    data=Path(__file__).parent/'data'/case
    folder=Path(folder)
    key=case.replace('/','__')+'_'+arm
    box=folder.parent/'scratch'/key
    box.mkdir(exist_ok=True,parents=True)
    gin=box/'config.gin'
    txt=(data/'config.gin').read_text().replace('__CASE__/metrics',(box/'metrics').as_posix())
    gin.write_text(txt.replace('__CASE__',data.as_posix()))
    for f in ('config.yaml','zone_map.npy','floor_plan.npy'):
        (box/f).write_bytes((data/f).read_bytes())
    cold=[]; hot=[]; temps=[]; counts=[0,0]; occ=hashlib.sha256()
    def record(env,p,stamp,action,info,response):
        zone=list(info.zone_reward_infos.values())
        people=np.asarray([z.average_occupancy for z in zone],dtype='<f8')
        occ.update(people.tobytes())
        t=np.array([z.zone_air_temperature for z in zone])
        cold.append(sum(n*max(0,z.heating_setpoint_temperature-z.zone_air_temperature) for n,z in zip(people,zone)))
        hot.append(sum(n*max(0,z.zone_air_temperature-z.cooling_setpoint_temperature) for n,z in zip(people,zone)))
        temps.append(t.min())
        counts[0]+=int(getattr(p,"diag",{}).get("changed",0))
        counts[1]+=int(getattr(p,"log",{}).get("changed",False))
        if p.stats.get("guarded_steps"):raise RuntimeError("Lệnh dự phòng")
    trace,meta=project.run(gin,8640,71004,lambda m,s:make(arm,m,s),record=record)
    assert len(cold)==8640
    row=dict(case=case,arm=arm,version=os.environ["MARGIN_VERSION"],zone_sha=occ.hexdigest(),
             **meta,**{k:float(np.mean(trace[k])) for k in ("score","comfort","energy","carbon")},
             cold=float(sum(cold)),hot=float(sum(hot)),tmin=float(min(temps)-273.15),
             margin_changes=counts[0],lead_changes=counts[1])
    assert abs(row["score"]-sum(row[k] for k in ("energy","comfort","carbon")))<1e-7
    row["score"]=abs(row["score"])
    np.savez_compressed(folder/(key+'.npz'),**trace,cold=cold,hot=hot,tmin=temps)
    (folder/(key+'.json')).write_text(json.dumps(row,allow_nan=False))
    print("Hoàn thành",case,arm,row["score"],flush=True)

if __name__=="__main__":one(*sys.argv[1:])
