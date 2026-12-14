"""Đối soát độc lập dev14. Đọc notebook và ZIP, không gọi simulator."""
import ast
from collections import Counter
from contextlib import redirect_stdout
import csv
from hashlib import sha256
import io
import json
import lzma
from base64 import b64decode
from pathlib import Path
import os
import re
import sys
import tempfile
from zipfile import ZipFile, BadZipFile

import numpy as np
import yaml

DATA = Path("experiments/v23c/dev14").resolve()
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "reports/tracks"
ARMS = ("v23c", "D1", "AM", "A", "AD", "ADB")
SHA = "2d6d80d9475dcaeb17ea7020144df704b9a9c9e1ac8f2ff2a7ab21d5a8496fdc"


def notebooks():
    schedule = {}
    cases = json.loads((DATA/"cases.json").read_bytes())
    for i in range(1, 8):
        name = f"v23c_dev14_{i}"
        cells = json.loads((DATA/name/(name+".ipynb")).read_bytes())["cells"]
        _, config, bundle, setup, execute = ["".join(c["source"]) for c in cells]
        def literal(src, var):
            return ast.literal_eval(next(n.value for n in ast.parse(src).body
                                        if isinstance(n, ast.Assign) and n.targets[0].id == var))
        assert literal(config, "NAME") == name and tuple(literal(execute, "arms")) == ARMS
        schedule[i] = literal(config, "CASES")
        assert len(schedule[i]) == 2
        payload = lzma.decompress(b64decode(re.search(r"b64decode\('([^']+)", bundle)[1]))
        assert sha256(payload).hexdigest() == literal(bundle, "EXPECTED") == SHA
        if i == 1:
            common = (bundle, setup, execute)
        else:
            assert common == (bundle, setup, execute)
    assert Counter(c for group in schedule.values() for c in group) == Counter(cases.keys())
    with ZipFile(io.BytesIO(payload)) as z:
        assert z.testzip() is None and json.loads(z.read("cases.json")) == cases
        for case, meta in cases.items():
            prefix = "data/"+case+"/"
            for field in ("floor_plan.npy", "zone_map.npy"):
                assert sha256(z.read(prefix+field)).hexdigest() == meta["hashes"][field]
            gin = z.read(prefix+"config.gin").decode()
            assert gin.count("__CASE__") == 3
            base = yaml.safe_load(z.read(prefix+"config.yaml"))["output_base_dir"].replace(chr(92),"/")
            restored = gin.replace("__CASE__", base+"/"+case).encode()
            assert sha256(restored).hexdigest() == meta["hashes"]["config.gin"]
        files = {k:z.read(k) for k in z.namelist() if k.endswith(".py")}
    return schedule, files


def check_policy(files):
    """Tiến trình riêng. Chỉ nhập các mô-đun policy từ gói đã xác minh."""
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
        for k, data in files.items():
            target = Path(folder)/k
            assert target.resolve().is_relative_to(Path(folder).resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        sys.path.insert(0, folder)
        os.environ["MARGIN_STARTER"] = folder
        with redirect_stdout(io.StringIO()):
            import benchmark as b
            import lead, risk, policy
            from test_v23c_margin import meta
            from hvac.policies.v20_t6_base.policy import V20Policy
            for name in files:
                module = sys.modules.get(name[:-3].replace("/", "."))
                if module:
                    assert Path(module.__file__).resolve() == (Path(folder)/name).resolve()
            expected = dict(BASE_MARGIN=0.020360496932592592, COMFORT_W_PER_K=35237.090026117505,
                            DISTURBANCE_RATE=0.8259445016524578, ELECTRIC_WEIGHT=2.009121718601456,
                            GAIN_RATE=0.006650783533799746, LEAD_BASE_HOURS=0.15637816981911082,
                            LEAD_HOURS_PER_K=0.10568562980518825, MARGIN_SIGMA=2.3250934948652398)
            assert lead.PARAMS == risk.PARAMS == policy.PARAMS == expected
            ref = type("Reference", (V20Policy,), expected)(meta())
            objs = {arm:b.make(arm, meta()) for arm in ARMS}
            for arm, p in objs.items():
                assert {k:getattr(p,k) for k in expected} == expected
                assert getattr(p,"mode",None) == ("early" if arm in ("A","AD","ADB") else None)
                assert getattr(p,"arm",None) == ("D1" if arm in ("AM","D1","AD","ADB") else None)
                assert getattr(p,"enabled",False) == (arm == "ADB")
                assert getattr(p,"late_offset",None) == (0. if arm=="AM" else
                                                        -.015 if arm in ("D1","AD","ADB") else None)
            mro = type(objs["ADB"]).__mro__
            def owners(method):
                return [c.__name__ for c in mro if method in vars(c)]
            assert owners("_targets") == ["Risk","Margin","PreflushControl","V2Policy",
                                           "CoolingSchedule","HbdSchedule"]
            assert owners("_dispatch") == ["Risk","PreflushControl","V2Policy","HbdDispatch"]
            assert owners("reset") == ["Risk","AD","Margin","LeadPolicy","PreflushControl",
                                       "V2Policy","ModularHbdPolicy"]
            assert len([c for c in mro if c.__name__ == "V23c"]) == 3
            assert mro.count(V20Policy) == 1
            # Tìm ghi đè trường giữa ba phần mở rộng, kể cả các phép gán theo chỉ số.
            def writes(name):
                keys = set()
                for node in ast.walk(ast.parse(files[name+".py"])):
                    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                        if node.value.id == "self" and isinstance(node.ctx, ast.Store):
                            keys.add(node.attr)
                return keys
            m, l, r = map(writes, ("policy","lead","risk"))
            assert ((m & l)|(m & r)|(l & r)) == {"last_action"}
            assert {"events","minutes"} <= m and {"risk_events","risk_minutes"} <= r
            assert b.Morning.late_offset == 0 and b.Margin.late_offset == -.015

            def act(p, obs):
                a = p.get_action(obs.copy())
                assert not p.stats.get("guarded_steps")
                for k, n, lo in (("continuous_action",9,-1), ("discrete_action",2,0)):
                    assert a[k].shape == (n,) and np.isfinite(a[k]).all()
                    assert np.all((lo <= a[k]) & (a[k] <= 1))
                return tuple(a[k].tobytes() for k in sorted(a))

            # So sánh từng byte với cấu hình tắt riêng từng can thiệp.
            off = b.make("ADB",meta())
            off.enabled = False
            no_margin = b.make("AD",meta())
            no_margin.arm = "v23c"
            no_lead = b.make("AD",meta())
            no_lead.mode = "v23c"
            all_off = b.make("ADB",meta())
            all_off.enabled, all_off.arm, all_off.mode = False, "v23c", "v23c"
            rng = np.random.default_rng(212)
            seq = []
            first = {a:[] for a in ARMS}
            for i in range(180):
                hour = 7+i/12
                now = int(9 <= hour < 18)
                t = 300.5 if i<28 else 297.5+2.5*np.sin(i/9)
                obs = np.array([t,t+rng.normal(0,.3),now,2*now,305.])
                seq.append(obs)
                for p in [ref,off,no_margin,no_lead,all_off,*objs.values()]:
                    p._clock = lambda obs, h=hour: (h,1)
                for arm, p in objs.items():
                    first[arm].append(act(p,obs))
                assert first["v23c"][-1] == act(ref,obs) == act(all_off,obs)
                assert first["AD"][-1] == act(off,obs)
                assert first["D1"][-1] == act(no_lead,obs)
                assert first["A"][-1] == act(no_margin,obs)
            # Reset và phát lại toàn bộ, gồm trạng thái cũ có thể chưa được xóa.
            for arm,p in objs.items():
                p.reset()
                assert p.k == 0 and not p.applied and p.seen is None
                if arm in ("AD","ADB","A"):
                    assert p.mode == "early" and not p.commands and not p.recovery.rates
                if arm in ("AD","ADB","AM","D1"):
                    assert not p.events.any() and not p.minutes.any() and not p.offset.any()
                if arm == "ADB":
                    assert not p.risk_events and not p.counts and not p.recent and not p.history.any()
                for i,obs in enumerate(seq):
                    p._clock = lambda obs, h=7+i/12: (h,1)
                    assert first[arm][i] == act(p,obs), (arm,i)
            # Ép A kích hoạt trước giờ. Khi đó D giữ nguyên và B siết thêm cận trên.
            controls = {a:b.make(a,meta()) for a in ARMS}
            bounds = {}
            for arm,p in controls.items():
                p._clock = lambda obs:(8.25,1)
                if hasattr(p,"recovery"):
                    p.recovery.rates.extend([1.]*16)
                    p.recovery.delays.extend([.15]*3)
                act(p,np.array([300.,300.,0.,0.,304.]))
                bounds[arm] = p.debug[2]
            for arm in ("A","AD","ADB"):
                assert controls[arm].log["changed"], controls[arm].log
            np.testing.assert_array_equal(bounds["A"],bounds["AD"])
            assert (bounds["ADB"] < bounds["AD"]).all()
            p = controls["ADB"]
            assert p.counts["treated"] and p.risk_events and not p.events.any()
            assert type(p.risk_minutes) is int and p.minutes.shape == (2,)
            # Chuyển sáng sang chiều liên tục để thấy quán tính AM.
            p = controls["AM"]
            offsets = []
            for i in range(7):
                p.seen = np.array([297.,297.])
                p.noise[:] = .03
                p._targets(np.array([297.,297.,1.,2.,303.]),p.seen,12.75+i/12,1)
                offsets.append(p.offset[0])
            np.testing.assert_allclose(offsets,[.01,.02,.025,.015,.005,0,0],atol=1e-12)
        print("Đạt kiểm thử MRO, không trùng biến trạng thái, parity và phát lại sau reset.")
        print("AM qua ranh giới bốn giờ", np.round(offsets,5))
        print("Chuỗi kế thừa", [c.__module__+"."+c.__name__ for c in mro])
        print("Số bước khác v23c trên dữ liệu giả",
              {a:sum(x!=y for x,y in zip(v,first["v23c"])) for a,v in first.items()})



FIELDS = ("hour","weekday","fan_w","cooling_w","pump_w","gas_w","comfort","energy",
          "carbon","deviation_people","people","mean_zone_k","score","cold","hot","tmin")


def result(i):
    return DATA/"results"/str(i)/f"v23c_dev14_{i}.zip"


def progress():
    print((DATA/"status.log").read_text(encoding="utf8").splitlines()[-1])
    ready = []
    for i in range(1,8):
        try:
            with ZipFile(result(i)) as z:
                names = z.namelist()
                if (len(set(names)) == len(names) == 24 and z.testzip() is None and
                        sum(k.endswith(".json") for k in names)==12 and
                        sum(k.endswith(".npz") for k in names)==12):
                    ready.append(i)
                else:
                    print("Gói chưa đủ hoặc sai CRC",i)
        except (OSError, BadZipFile, EOFError):
            if result(i).exists():
                print("Đang tải hoặc ZIP lỗi",i)
    print("Các lô đọc được",ready)
    return ready


def verify_trace(z,case,arm):
    key = case.replace("/","__")+"_"+arm
    row = json.loads(z.read(key+".json"))
    assert (row["case"], row["arm"],row["version"],row["steps"],row["seed"]) == (
        case,arm,SHA,8640,71004)
    for k in ("zone_sha","initial_sha","occupancy_sha","action_sha"):
        assert re.fullmatch("[0-9a-f]{64}",row[k])
    with np.load(io.BytesIO(z.read(key+".npz")),allow_pickle=False) as arrays:
        assert set(arrays.files) == set(FIELDS)
        t = {k:arrays[k] for k in FIELDS}
    assert all(x.shape == (8640,) and np.isfinite(x).all() for x in t.values())
    parts = t["energy"]+t["carbon"]+t["comfort"]
    np.testing.assert_allclose(t["score"],parts,rtol=1e-6,atol=1e-8)
    np.testing.assert_allclose(t["cold"]+t["hot"],t["deviation_people"],rtol=1e-10,atol=1e-9)
    assert np.all((t["hour"]>=0)&(t["hour"]<24)) and np.min(t["people"])>=0
    values = {k:float(np.mean(t[k],dtype=np.float64)) for k in ("energy","carbon","comfort","score")}
    values["score"] = abs(values["score"])
    values.update(tmin=float(t["tmin"].min()-273.15),cold=float(t["cold"].sum()),hot=float(t["hot"].sum()))
    for k,v in values.items():
        assert np.isclose(row[k],v,rtol=1e-11,atol=1e-12),(case,arm,k,row[k],v)
    occupancy = sha256(np.asarray(t["people"],dtype="<f8").tobytes()).hexdigest()
    assert occupancy == row["occupancy_sha"]
    row.update(score_error=abs(values["score"]-row["score"]),max_step_error=float(abs(t["score"]-parts).max()),
               people_sha_matches=int(occupancy==row["occupancy_sha"]),people_sha=occupancy,**values)
    return row,t


def audit(schedule,ready):
    rows = []
    for i in ready:
        with ZipFile(result(i)) as z:
            expected = {case.replace("/","__")+"_"+arm+ext for case in schedule[i]
                        for arm in ARMS for ext in (".npz",".json")}
            assert set(z.namelist()) == expected
            for case in schedule[i]:
                pair = {a:verify_trace(z,case,a) for a in ARMS}
                    # Kiểm tra cả các cặp ngoài đối chứng, gồm AD so với D1.
                for j,left in enumerate(ARMS):
                    for right in ARMS[:j]:
                        lr,lt = pair[left]
                        rr,rt = pair[right]
                        if lr["action_sha"] == rr["action_sha"]:
                            assert all(np.array_equal(lt[k],rt[k]) for k in lt)
                        if {left,right} in ({"A","v23c"},{"AD","D1"}) and not (
                                lr["lead_changes"] or rr["lead_changes"]):
                            assert lr["action_sha"] == rr["action_sha"]
                for arm,(row,t) in pair.items():
                    base,bt = pair["v23c"]
                    for k in ("initial_sha","occupancy_sha","zone_sha","seed","steps","version",
                              "people_sha","rate_g","rate_e"):
                        assert row[k] == base[k],(case,arm,k)
                    for k in ("hour","weekday","people"):
                        assert np.array_equal(t[k],bt[k]),(case,arm,k)
                    parent = {"ADB":"AD","AD":"A","AM":"D1"}.get(arm,"v23c")
                    ref,tr = pair[parent]
                    diff = (t["score"]!=tr["score"])
                    same = row["action_sha"] == ref["action_sha"]
                    if same:
                        assert all(np.array_equal(t[k],tr[k]) for k in t),(case,arm)
                    assert arm in ("A","AD","ADB") or row["lead_changes"]==0
                    assert arm in ("D1","AM","AD","ADB") or row["margin_changes"]==0
                    rows.append(dict(batch=i,case=case,arm=arm,group=json.loads((DATA/"cases.json").read_bytes())[case]["group"],
                                     **{k:row[k] for k in ("steps","seed","score","energy","carbon","comfort",
                                        "cold","hot","tmin","score_error","max_step_error","lead_changes",
                                        "margin_changes","people_sha_matches","people_sha","initial_sha","zone_sha",
                                        "occupancy_sha","action_sha","version")},
                                     delta=row["score"]-base["score"],parent=parent,
                                     delta_parent=row["score"]-ref["score"],same_actions_parent=int(same),
                                     changed_score_steps=int(diff.sum()),
                                     first_score_diff=int(diff.argmax()) if diff.any() else -1))
        print("Đã kiểm tra lô", i)
    return rows


def summarize(rows):
    assert len(rows)==84 and len(set((r["case"],r["arm"]) for r in rows))==84
    path = OUT/"dev14_C.csv"
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("Sai số điểm và sai số bước lớn nhất",max(r["score_error"] for r in rows),
          max(r["max_step_error"] for r in rows))
    print("SHA người tái lập",sum(r["people_sha_matches"] for r in rows))
    cases = [r["case"] for r in rows if r["arm"]=="v23c"]
    buildings = np.array([c.split("/")[0] for c in cases])
    ids = np.unique(buildings)
    draws = np.random.default_rng(71004).integers(len(ids),size=(20000,len(ids)))
    table = {(r["case"],r["arm"]):r["score"] for r in rows}
    for arm,ref in [(arm,"v23c") for arm in ARMS[1:]] + [
            ("AM","D1"),("AD","A"),("ADB","A"),("ADB","AD")]:
        base = np.array([table[c,ref] for c in cases])
        delta = np.array([table[c,arm] for c in cases])-base
        blocks = np.array([[delta[buildings==i].sum(),base[buildings==i].sum()] for i in ids])
        x,y = blocks[draws].sum(1).T
        leave = [100*delta[buildings!=i].sum()/base[buildings!=i].sum() for i in ids]
        print(arm,ref,"Δ %",100*delta.sum()/base.sum(),"KTC",np.quantile(100*x/y,[.025,.975]),
              "bỏ một tòa",min(leave),max(leave),"thắng",int((delta<0).sum()),
              "xấu nhất",cases[delta.argmax()],delta.max())
    for arm in ARMS:
        selected = [r for r in rows if r["arm"]==arm]
        print(arm,{k:float(np.mean([r[k] for r in selected])) for k in
                   ("score","delta","delta_parent","energy","carbon","comfort")},
              "thắng",sum(r["delta"]<0 for r in selected),
              "trùng lệnh nhánh cha",sum(r["same_actions_parent"] for r in selected),
              "thay đổi lead và margin",sum(r["lead_changes"] for r in selected),
              sum(r["margin_changes"] for r in selected))


if __name__ == "__main__":
    if "--status" in sys.argv:
        progress()
    else:
        schedule,files = notebooks()
        print("Bảy notebook khớp SHA và 42 hash kịch bản", SHA)
        if "--trace" not in sys.argv:
            check_policy(files)
        ready = progress()
        rows = audit(schedule,ready)
        if len(ready)==7:
            summarize(rows)
