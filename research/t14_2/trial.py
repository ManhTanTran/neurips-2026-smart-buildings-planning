"""T14.2 · Mỗi tiến trình chạy một cặp tòa và seed độc lập."""
import os
import sys
import json
import random
import traceback
import subprocess
from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir
from hashlib import sha256
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = Path("/kaggle/working/t142")
CASES = ["building_1015/minneapolis_2","building_1010/phoenix_3","building_1012/atlanta_3"]
PLAN = [(c,s) for c in CASES for s in (73001,73002)]
STARTS = [d*288-36 for d in (1,2,3,4,5,8,9,10,11,12)]
ARMS = (0,-15,15,30,60)
WEEK = 2016
FEATURES = ["cold","hot","cold_mean","hot_mean","oat","scale","monday","noise"]
FIELDS = ["score","comfort","energy","carbon","people","engaged","lead","raw","effective","gap","temp"]
def tag(i):
    return PLAN[i][0].replace("/","_")+"_"+str(PLAN[i][1])


def save(path, **data):
    tmp=path.with_suffix(".tmp")
    with tmp.open("wb") as f:
        np.savez_compressed(f,**data)
    tmp.replace(path)
    path.with_suffix(".sha256").write_text(sha256(path.read_bytes()).hexdigest())


def read(path):
    if not path.exists() or not path.with_suffix(".sha256").exists():
        return None
    if sha256(path.read_bytes()).hexdigest()!=path.with_suffix(".sha256").read_text():
        return None
    with np.load(path,allow_pickle=False) as f:
        return dict(f)


class Sim:
    def __init__(self,i):
        from smart_buildings import evaluate
        from adapter import make_policy
        from modified import SubmissionPolicy
        case,seed=PLAN[i]
        config=Path("smart_buildings/training_scenarios")/f"{case}_{seed}/config.gin"
        config=config.resolve()
        random.seed(1701)
        np.random.seed(1701)
        self.validate=evaluate.validate_action
        env=self.env=evaluate.load_hybrid_environment(config)
        env.metrics_path=None
        self.spec=env.action_spec()
        meta=evaluate.create_building_meta_data(env,config.parent)
        self.p=make_policy(SubmissionPolicy,"base")(meta,self.spec)
        env.building._occupancy._random_state.seed(seed)
        self.obs,_=env.reset()
        original=env.get_reward_info_and_response
        def capture():
            self.measured=original()
            return self.measured
        env.get_reward_info_and_response=capture

    def features(self):
        p=self.p
        stamp=self.env.building.current_timestamp
        assert (stamp.hour,stamp.minute)==(3,0)
        obs=np.asarray(self.obs,dtype=float).reshape(-1)
        temps=p._zone_temperatures(obs)
        cold=np.maximum(p.comfort[0]-temps,0)
        hot=np.maximum(temps-p.comfort[1],0)
        oat=[p._kelvin(obs[c],"outside_air_temperature_sensor",290.) for c in p.outside_col if c is not None]
        _,dow=p._clock(obs)
        x=np.array([cold.max(),hot.max(),cold.mean(),hot.mean(),np.mean(oat) if oat else 290.,
                    p.lead_scale,float(dow==0),np.mean(p.noise)])
        assert np.isfinite(x).all()
        return x

    def step(self,offset=0):
        p=self.p
        p.delta_min=offset
        action=self.validate(p.get_action(self.obs),self.spec)
        if p.sense_dead or p.stats.get("guarded_steps"):
            raise ValueError("Controller kích hoạt dự phòng")
        self.measured=None
        self.obs,reward,end,trunc,_=self.env.step(action)
        if end or trunc or self.measured is None:
            raise ValueError("Mô phỏng dừng sớm")
        info,r=self.measured
        parts=(-.6*r.normalized_productivity_regret,.2*r.normalized_energy_cost,.2*r.normalized_carbon_emission)
        if not np.isclose(sum(parts),-reward,atol=1e-8,rtol=1e-6):
            raise ValueError("Sai reward")
        counts=np.array([info.zone_reward_infos[z.replace("VAV_","room_")].average_occupancy for z in p.zones],dtype="<f8")
        a=sha256(action["continuous_action"].tobytes()+action["discrete_action"].tobytes()).hexdigest()
        row=(-reward,*parts,r.total_occupancy,p.t14[5],p.lead_scale,p.t14[2],p.t14[3],p.t14[6],np.mean(p.seen))
        return row,a,sha256(counts.tobytes()).hexdigest(),sha256(self.obs.tobytes()).hexdigest()


def arrays(rows):
    a,b,c,d=zip(*rows)
    return dict(values=np.asarray(a,dtype=float),commands=np.asarray(b,dtype="S64"),
                occupancy=np.asarray(c,dtype="S64"),obs=np.asarray(d,dtype="S64"))


def branch(sim,start,offset,path):
    # Khôi phục cả RNG đối lưu Numba theo thí nghiệm T9.
    from numba import _helperlib as lib
    state=random.getstate()
    npstate=np.random.get_state()
    convection=lib.rnd_get_state(lib.rnd_get_np_state_ptr())
    pid=os.fork()
    if pid==0:
        try:
            random.setstate(state)
            np.random.set_state(npstate)
            lib.rnd_set_state(lib.rnd_get_np_state_ptr(),convection)
            rows=[sim.step(offset if k<36 else 0) for k in range(576)]
            save(path,start=start,offset=offset,**arrays(rows))
        except BaseException:
            traceback.print_exc()
            os._exit(1)
        os._exit(0)
    if os.waitstatus_to_exitcode(os.waitpid(pid,0)[1]):
        raise RuntimeError(f"Lỗi nhánh {path.name}")


def choose(train,x):
    # Hồi quy kernel trên lợi ích ghép cặp, cố định thang đo trước khi chấm.
    scale=np.array([4,4,2,2,10,1,1,.15])
    dist=(((train["features"]-x)/scale)**2).sum(1)
    nearest=np.argsort(dist,kind="stable")[:5]
    weight=1/(.25+dist[nearest])
    gain=np.average(train["gain"][nearest],axis=0,weights=weight)
    return ARMS[int(np.argmax(gain))] if gain.max()>.001 else 0


def simulate(i,mode):
    key=tag(i)
    dest=OUT/f"{key}_{mode}.npz"
    if read(dest) is not None:
        return
    sim=Sim(i)
    rows=[]
    features=[]
    decisions=[]
    train=read(OUT/"model.npz") if mode=="live" else None
    delta=0
    for t in range(2*WEEK):
        if t in STARTS:
            x=sim.features()
            features.append(x)
            if mode=="base":
                # Quỹ đạo cha là nhánh 0, phát lại riêng 0 ở đầu mỗi tuần.
                arms=ARMS if t in (STARTS[0],STARTS[5]) else ARMS[1:]
                for arm in arms:
                    path=OUT/f"{key}_{t}_{arm}.npz"
                    if read(path) is None:
                        branch(sim,t,arm,path)
                print("Đã tách nhánh",key,t,flush=True)
            elif t>=WEEK:
                delta=choose(train,x)
                decisions.append(delta)
        if t%288==0:
            delta=0
        rows.append(sim.step(delta))
        if mode=="base" and t+1-576 in (STARTS[0],STARTS[5]):
            start=t+1-576
            test=read(OUT/f"{key}_{start}_0.npz")
            for field,arr in arrays(rows[-576:]).items():
                np.testing.assert_array_equal(arr,test[field],err_msg=f"Sai nhánh 0 tại {key} {start} {field}")
            print("Đã khớp nhánh 0",key,start,flush=True)
    data=arrays(rows)
    if mode=="live":
        base=read(OUT/f"{key}_base.npz")
        for k in data:
            np.testing.assert_array_equal(data[k][:WEEK],base[k][:WEEK])
        np.testing.assert_array_equal(data["occupancy"],base["occupancy"])
    else:
        for t in STARTS:
            for arm in ARMS:
                if arm==0 and t not in (STARTS[0],STARTS[5]):
                    continue
                b=read(OUT/f"{key}_{t}_{arm}.npz")
                for k in data if arm==0 else ["occupancy"]:
                    np.testing.assert_array_equal(data[k][t:t+576],b[k],err_msg=f"{key}, {t}, {arm}, {k}")
    save(dest,features=features,decisions=decisions,**data)
    print("Hoàn thành",mode,key,flush=True)


def report(out):
    import pandas as pd
    records=[]
    train_x,train_y=[],[]
    for i,(case,seed) in enumerate(PLAN):
        key=tag(i)
        base=read(out/f"{key}_base.npz")
        for j,t in enumerate(STARTS):
            ref=base["values"][t:t+576]
            costs=[]
            for arm in ARMS:
                path=out/f"{key}_{t}_{arm}.npz"
                if arm or t in (STARTS[0],STARTS[5]):
                    b=read(path)
                    assert int(b["start"])==t and int(b["offset"])==arm
                    for k in (["values","obs","occupancy","commands"] if not arm else ["occupancy"]):
                        np.testing.assert_array_equal(b[k],base[k][t:t+576])
                v=b["values"] if arm else ref
                assert v.shape==(576,len(FIELDS)) and np.isfinite(v).all()
                d1,d2=v[:288],v[288:]
                costs.append(d1[:,0].sum())
                active=np.flatnonzero(d1[:36,5])
                records.append(dict(case=case,seed=seed,week=1+j//5,weekday=j%5,arm=arm,
                    **dict(zip(FEATURES,base["features"][j])),
                    **dict(zip(FIELDS[:5],d1[:,:5].sum(0))),start_min=180-int(active[0])*5 if active.size else 0,
                    next_cost=d2[:,0].sum(),delta24=(d1[:,0]-ref[:288,0]).sum(),
                    delta_next=(d2[:,0]-ref[288:,0]).sum(),delta48=(v[:,0]-ref[:,0]).sum(),
                    lead_change=v[288,6]-ref[288,6],temp_change=v[288,10]-ref[288,10]))
            if j<5:
                train_x.append(base["features"][j])
                train_y.append(1-np.array(costs)/costs[0])
    df=pd.DataFrame(records)
    df.to_csv(out/"paired.csv",index=False,encoding="utf-8-sig")
    save(out/"model.npz",features=np.asarray(train_x),gain=np.asarray(train_y))
    print("Đã xác minh",len(records),"kết quả 24 và 48 giờ, gồm đối chứng.",flush=True)


def live_report(out):
    import pandas as pd
    result=[]
    for i,(case,seed) in enumerate(PLAN):
        base=read(out/f"{tag(i)}_base.npz")
        live=read(out/f"{tag(i)}_live.npz")
        np.testing.assert_array_equal(base["occupancy"],live["occupancy"])
        for mode,d in (("base",base),("live",live)):
            result.append(dict(case=case,seed=seed,mode=mode,
                  **dict(zip(FIELDS[:4],d["values"][WEEK:,:4].mean(0))),actions=str(d["decisions"].tolist())))
    pd.DataFrame(result).to_csv(out/"live.csv",index=False,encoding="utf-8-sig")


if __name__=="__main__":
    if sys.platform!="linux" or not Path("/kaggle/input").is_dir():
        raise RuntimeError("Chỉ chạy mô phỏng trên Kaggle")
    if sys.argv[1]=="worker":
        with chdir(ROOT/"starter-kit"):
            simulate(int(sys.argv[2]),sys.argv[3])
    else:
        for mode in ("base","live"):
            def run(i):
                subprocess.run([sys.executable,"-B","-u",__file__,"worker",str(i),mode],check=True)
            with ThreadPoolExecutor(max_workers=int(sys.argv[1])) as pool:
                list(pool.map(run,range(len(PLAN))))
            (report if mode=="base" else live_report)(OUT)


