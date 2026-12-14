"""Điều phối các ca độc lập và kiểm tra mốc kích hoạt, không dùng điểm để dừng."""
import copy
from collections import deque
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from .policy import controller as make_controller
from research.energy.breakdown import run

HERE = Path(__file__).resolve().parent
OUT = Path("/kaggle/working")

HOT = ("1015","1013","1028","1007")
CHECK = ("1015","1030")
ARMS = ("M1","M3","T","O")


def number(case):
    return case[9:13]


def gatefile(arm, num):
    return OUT / f"moc_{arm}_{num}.json"


def passed(arm):
    return any(json.loads(gatefile(arm,i).read_text())["changes"] for i in HOT)


def wait(paths):
    start = time.monotonic()
    while not all(p.exists() for p in paths):
        if (HERE/"loi").exists() or time.monotonic()-start > 14400:
            raise RuntimeError("Không đủ biên nhận ở mốc kiểm tra.")
        time.sleep(1)


def empty_until_close(occupied, hours):
    mask = np.zeros_like(occupied)
    for k in reversed(range(len(hours))):
        if 13 <= hours[k] < 19:
            mask[k] = ~occupied[k]
            if k+1<len(hours) and hours[k+1]<19:
                mask[k] &= mask[k+1]
    return mask


class StopBranch(Exception):
    pass


def execute(arm, case, *, base, t11, dispatch, reference):
    B0 = base
    REF = reference

    def controller(branch, enabled=True):
        return make_controller(branch, base=base, t11=t11, dispatch=dispatch, enabled=enabled)

    num = number(case)
    check = arm == "T" and num in CHECK
    gated = arm in ("M1","M3") and num in HOT
    forecast, errors, labels, rows, gaps = {}, [], [], [], []
    people = hashlib.sha256()
    commands = hashlib.sha256()
    end = None
    if arm == "O":
        mask = np.load(f"trong_{num}.npy")

    class Checked(controller(arm)):
        def __init__(self, meta, spec):
            super().__init__(meta,spec)
            if arm == "O":
                self.oracle = mask
            if check:
                self.shadows = [B0(meta,spec)] + [controller(a,False)(meta,spec) for a in ARMS]

        def get_action(self, obs):
            if check and self.k<576:
                expected = self.shadows[0]._decide(obs)
                for p in self.shadows[1:]:
                    other = p._decide(obs)
                    if p.sense_dead or any(expected[k].tobytes()!=other[k].tobytes() for k in expected):
                        raise ValueError(f"Sai lệnh khi tắt ở {case}, bước {self.k}, {type(p)}")
            # Đối chứng trên cùng trạng thái, không chạy thêm simulator.
            shadow = copy.copy(self)
            shadow.__dict__ = {k: copy.deepcopy(v) if isinstance(v,(list,dict,np.ndarray,deque)) and
                               k not in ("meta","oracle","shadows","forecasts","act_norm","obs_norm") else v
                               for k,v in vars(self).items()}
            shadow.__class__ = B0
            baseline = shadow._decide(obs)
            result = self._decide(obs)
            self.diff = any(result[k].tobytes()!=baseline[k].tobytes() for k in result)
            if self.stats.get("guarded_steps") or self.sense_dead:
                raise ValueError(f"Lỗi policy tại {case} bước {self.k}")
            return result

    def record(env,p,stamp,action,info,resp):
        nonlocal end
        k = len(rows)
        hour = stamp.hour+stamp.minute/60
        if p.k!=k+1 or (stamp.dayofweek*288+round(hour*12))!=(6*288+72+k)%2016:
            raise ValueError("Sai đồng hồ mô phỏng.")
        zone = [info.zone_reward_infos[z.replace("VAV_","room_")] for z in p.zones]
        occ = np.array([z.average_occupancy for z in zone],dtype="<f8")
        people.update(occ.tobytes())
        if arm=="T":
            labels.append(occ>0)
        if arm=="M1":
            for when,g,pred,failed in p.forecasts:
                forecast.setdefault(when,[]).append((g,pred,failed,k))
            p.forecasts.clear()
            for g,pred,failed,issued in forecast.pop(k+1,[]):
                actual = np.array([z.zone_air_temperature for z in zone])[g]
                errors.extend((issued,k+1,int(i),int(failed),y,x) for i,y,x in zip(g,pred,actual))
        window = 372<=k<1308 and 13<=hour<19 and occ.sum()>0
        detected = (p.released | getattr(p,"extra",False)) & window
        rows.append((p.diff,getattr(p,"eligible",False),np.sum(window & (occ==0)),
                     np.sum(detected & (occ==0)),np.sum(detected & (occ>0))))
        if check and k==575:
            (HERE/("ok"+num)).touch()
            print("Khớp 576 bước khi tắt cả bốn nhánh",case,flush=True)
            wait([HERE/"tiep"])
        if gated:
            commands.update(hashlib.sha256(action["continuous_action"].tobytes()+action["discrete_action"].tobytes()).hexdigest().encode())
            gaps.extend(p.gaps)
            if end is None and 6<=hour<19 and occ.sum()>0:
                end = (k//288+1)*288
            if k+1==end:
                changes,eligible = np.sum(rows,axis=0)[:2]
                assert bool(changes)==(commands.hexdigest()!=REF[case]["prefix"])
                report = dict(case=case,arm=arm,steps=end,changes=int(changes),eligible=int(eligible),
                              reasons=dict(p.reasons),gaps=gaps)
                f = gatefile(arm,num)
                f.with_suffix(".tmp").write_text(json.dumps(report))
                f.with_suffix(".tmp").replace(f)
                print("Mốc kiểm tra",arm,num,end,"đủ điều kiện",eligible,"đổi lệnh",changes,flush=True)
                wait([gatefile(arm,i) for i in HOT])
                if not passed(arm):
                    raise StopBranch
        if (k+1)%576==0:
            print("Tiến độ",arm,num,k+1,flush=True)

    config = Path("starter-kit/smart_buildings/training_scenarios") / case / "config.gin"
    try:
        series,meta = run(config,2880,74112,Checked,record=record)
    except StopBranch:
        print("Dừng nhánh không đổi lệnh",arm,num,flush=True)
        return
    meta["people_sha"] = people.hexdigest()
    for key in ("initial_sha","people_sha","occupancy_sha"):
        if meta[key]!=REF[case][key]:
            raise ValueError(f"Sai {key} ở {case}")
    if arm=="T":
        np.save(f"trong_{num}.npy",empty_until_close(np.array(labels),series["hour"]))
    np.savez_compressed(OUT/f"{arm}_{num}.npz",case=case,arm=arm,**meta,**series,
                        counters=rows,errors=np.asarray(errors).reshape(-1,6))
    print("Đã lưu",arm,case,meta["seconds"],flush=True)
