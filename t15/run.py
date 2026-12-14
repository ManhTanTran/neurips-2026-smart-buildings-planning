"""Chỉ thực thi trong notebook riêng trên Kaggle CPU."""
import hashlib, json, subprocess, sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np

OUT = Path("/kaggle/working")
if sys.platform != "linux" or not OUT.is_dir():
    raise RuntimeError("Chỉ chạy trên Kaggle.")
from base import B0
from research.energy.breakdown import run

REF = json.loads(Path("ref.json").read_text())


def digest(action):
    return hashlib.sha256(action["continuous_action"].tobytes() + action["discrete_action"].tobytes()).hexdigest()


def smoke(case):
    commands = []
    def record(env, p, stamp, action, info, resp):
        assert not p.stats.get("guarded_steps") and not p.sense_dead
        commands.append(digest(action))
    config = Path("starter-kit/smart_buildings/training_scenarios") / case / "config.gin"
    series, meta = run(config, 4, 74112, B0, record=record)
    assert meta["initial_sha"] == REF[case]["initial_sha"] and commands == REF[case]["first"]
    assert meta["seed"] == 74112 and meta["steps"] == 4 and not series["people"].any()
    path = OUT / (case.split("/")[0]+".json")
    path.write_text(json.dumps(dict(case=case, seconds=meta["seconds"], seed=74112, steps=4,
                                    initial_sha=meta["initial_sha"], commands=commands)))
    assert json.loads(path.read_text())["case"] == case
    print("Khớp 4 bước", case, meta["seconds"], flush=True)


def launch(args):
    subprocess.run([sys.executable,"-Bu","run.py",*args],check=True)


if __name__ == "__main__":
    mode, *args = sys.argv[1:]
    if mode=="recovery":
        from trial import execute, HOT, CHECK, number, passed, wait
        if args:
            try:
                execute(*args)
            except Exception:
                Path("loi").touch()
                raise
        else:
            cases = {number(c):c for c in REF}
            def batch(arm, nums):
                with ThreadPoolExecutor(4) as pool:
                    list(pool.map(launch, [(mode,arm,cases[i]) for i in nums]))
            # T dùng luôn 576 bước đầu để kiểm tra trước khi chạy dài.
            with ThreadPoolExecutor(1) as control:
                parity = control.submit(batch,"T",CHECK)
                wait([Path("ok"+i) for i in CHECK])
                batch("M1",HOT)
                Path("tiep").touch()
                batch("M3",HOT)
                parity.result()
            batch("T",[i for i in HOT if i not in CHECK])
            batch("T",[i for i in cases if i not in CHECK and i not in HOT])
            batch("O",HOT)
            for arm in ("M1","M3","O"):
                if arm=="O" or passed(arm):
                    batch(arm,[i for i in cases if i not in HOT])
    elif args:
        smoke(*args)
    else:
        start = time.monotonic()
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(launch, [(mode,c) for c in REF]))
        print("Tổng thời gian (giây)", time.monotonic()-start)
