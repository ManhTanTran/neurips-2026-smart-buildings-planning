"""Chạy trong Python của starter kit trên Kaggle CPU."""
from contextlib import chdir
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import pandas as pd

from . import t6
from .analysis import KEY, PARTS, aggregate, labels, metrics, paired
from .data import SCREEN, TRAIN, dev_cases, prepare, relocate
from .policy import PARAMS, Risk


def rollout(config, steps, seed, enabled, folder):
    from smart_buildings import evaluate

    random.seed(1701)
    np.random.seed(1701)
    start = perf_counter()
    env = evaluate.load_hybrid_environment(config)
    env.metrics_path = None
    spec = env.action_spec()
    policy = Risk(evaluate.create_building_meta_data(env, config.parent), spec)
    policy.enabled = enabled
    env.building._occupancy._random_state.seed(seed)
    obs, _ = env.reset()
    initial = sha256(obs.tobytes()).hexdigest()
    actions, people = sha256(), sha256()
    original = env.get_reward_info_and_response
    response = None

    def capture():
        nonlocal response
        info, response = original()
        return info, response

    env.get_reward_info_and_response = capture
    rows, gaps, forecasts = [], [], []
    elapsed = 0.
    for step in range(steps):
        stamp = env.building.current_timestamp
        tick = perf_counter()
        action = policy.get_action(obs)
        elapsed += perf_counter() - tick
        if policy.stats.get("guarded_steps"):
            raise RuntimeError(f"Policy đã dùng lệnh dự phòng ở bước {step}")
        action = evaluate.validate_action(action, spec)
        for key, value in action.items():
            if not np.isfinite(value).all() or np.any(abs(value) > 1) or (
                    key == "discrete_action" and np.any(value < 0)):
                raise ValueError(f"Lệnh sai biên tại bước {step}")
            actions.update(value.tobytes())
        response = None
        obs, reward, terminal, truncated, _ = env.step(action)
        if response is None or ((terminal or truncated) and step + 1 < steps):
            raise RuntimeError(f"Thiếu phản hồi hoặc dừng sớm {step}/{steps}")
        parts = (.2 * response.normalized_energy_cost, .2 * response.normalized_carbon_emission,
                 -.6 * response.normalized_productivity_regret)
        if not np.isclose(sum(parts), -reward, atol=1e-8, rtol=1e-6):
            raise ValueError("Sai phân rã điểm")
        people.update(np.float64(response.total_occupancy).tobytes())
        rows.append((str(stamp.date()), stamp.hour, policy.was_now, policy.minutes, policy.startup,
                     response.total_occupancy, reward, *parts))
        gaps.append(policy.gap)
        forecasts.append(policy.risk)
    seconds = perf_counter() - start
    trace = pd.DataFrame(rows, columns=["date", "hour", "now", "minutes", "startup", "people", "reward", *PARTS])
    trace.to_csv(folder / "trace.csv", index=False)
    pd.DataFrame(policy.events, columns=["step", "ahu", "zones", "shared", "other", "pressure_delta",
                                         "sat_delta"]).to_csv(folder / "ahu.csv", index=False)
    test = []
    if not enabled:
        frame = labels(trace, np.array(gaps), np.array(forecasts), policy.zones)
        frame.to_csv(folder / "labels.csv", index=False)
        for kind in ("lịch", "có người"):
            for minutes in (60, 30, 15):
                subset = frame[(frame.label == kind) & (frame.minutes == minutes)]
                for method in ("temperature", "risk"):
                    test.append(dict(label=kind, minutes=minutes, **metrics(subset, method, Risk.threshold)))
    early = trace.hour.between(6, 9)
    return dict(initial_sha=initial, occupancy_sha=people.hexdigest(), action_sha=actions.hexdigest(),
                score=abs(float(trace.reward.mean())), seconds=seconds, policy_seconds=elapsed,
                morning=-float(trace.reward[early].sum()) / steps, rest=-float(trace.reward[~early].sum()) / steps,
                comfort_06_10=float(trace.comfort[early].sum()) / steps,
                diagnostics=dict(policy.counts), detector=test, **trace[PARTS].mean().to_dict())


def original_weights(root, base, pairs):
    """Đọc biên nhận gốc để tái lập đúng thang điểm lịch sử."""
    spec = json.loads((root / "candidates/g01-02.json").read_text(encoding="utf8"))
    if spec != dict(base="hvac:v20", params=PARAMS):
        raise ValueError("Biên nhận g01-02 khác tham số v23c")
    originals = []
    for current in base:
        name = current["case"].replace("/", "__") + "-" + str(current["seed"]) + ".json"
        for arm in ("base", "g01-02"):
            row = json.loads((root / "train" / arm / name).read_text(encoding="utf8"))
            if any(current[k] != row[k] for k in KEY):
                raise ValueError(f"Khác nguồn T6 {arm}/{name}")
            if arm == "base":
                originals.append(row)
            elif row["action_sha"] != current["action_sha"] or not np.isclose(
                    row["score"], current["score"], rtol=1e-7, atol=1e-10):
                raise ValueError(f"Không tái hiện biên nhận g01-02/{name}")
    w = t6.winter_weights(originals)
    left = float(np.dot(w, [r["base_score"] for r in pairs]))
    right = float(np.dot(w, [r["risk_score"] for r in pairs]))
    return dict(v23c=left, risk=right, delta=right-left, pct=100*(right/left-1))


def summary(out, stage, base, pairs, complete):
    result = dict(stage=stage, complete=complete, baseline=base, pairs=pairs)
    if pairs:
        result["comparison"] = aggregate(pairs)
        unseen = [r for r in pairs if not r["selected"]]
        if unseen:
            result["outside_screen"] = aggregate(unseen)
        if complete and stage == "confirm":
            def pack(prefix):
                return [dict(**{k: r[k] for k in KEY}, climate=TRAIN[r["case"]]["climate"],
                             score=r[prefix + "score"], parts={k: r[prefix + k] for k in PARTS}) for r in pairs]
            result["t6_v23c_weights"] = t6.score(pack("base_"), pack("risk_"))
            if os.environ.get("V23C_T6"):
                result["t6_original_weights"] = original_weights(Path(os.environ["V23C_T6"]), base, pairs)
        pd.DataFrame(pairs).to_csv(out / f"{stage}_pairs.csv", index=False)
    t6.write_json(out / f"{stage}.json", result)


def run(stage, limit, out, starter, source, token):
    out.mkdir(parents=True, exist_ok=True)
    plan = dict(token=token, params=PARAMS, threshold=Risk.threshold, fraction=Risk.fraction, cap=Risk.cap)
    lock = out / "plan.json"
    if lock.exists() and json.loads(lock.read_text(encoding="utf8")) != plan:
        raise ValueError("Checkpoint khác mã hoặc tham số")
    t6.write_json(lock, plan)
    dev = dev_cases(source) if stage == "dev_14" else {}
    cases = {"smoke": SCREEN[:1], "screen": SCREEN, "confirm": TRAIN, "dev_14": dev}[stage]
    seeds = [71004] if dev else [73001, 73002] if stage == "confirm" else [73001]
    steps = 8640 if dev else 2016
    jobs = [(case, seed) for case in cases for seed in seeds]
    if stage in ("confirm", "dev_14"):
        previous = "screen" if stage == "confirm" else "confirm"
        if not (out / f"{previous}.json").exists() or not json.loads(
                (out / f"{previous}.json").read_text(encoding="utf8"))["complete"]:
            raise ValueError(f"Cần hoàn tất {previous} và nạp ZIP trước")
    base, pairs = [], []
    done = 0
    for enabled in (False, True):
        for i, (case, seed) in enumerate(jobs):
            tag = "risk" if enabled else "v23c"
            folder = out / case.replace("/", "__") / str(seed) / tag
            receipt = folder / "receipt.json"
            expected = dict(case=case, seed=seed, steps=steps, arm=tag, token=token,
                            selected=case in SCREEN and seed == 73001)
            if receipt.exists():
                row = json.loads(receipt.read_text(encoding="utf8"))
                assert all(row[k] == v for k, v in expected.items())
                for name, digest in row["files"].items():
                    assert t6.file_sha(folder / name) == digest
            else:
                if limit and done >= limit:
                    summary(out, stage, base, pairs, False)
                    print("Đã lưu lô, chạy lại để tiếp tục", flush=True)
                    return
                print("Đang chấm", case, seed, tag, flush=True)
                folder.mkdir(parents=True, exist_ok=True)
                with TemporaryDirectory(dir=out.parent) as tmp, chdir(starter):
                    config = relocate(dev[case], Path(tmp)) if dev else prepare(case, starter, Path(tmp))
                    row = dict(**expected, **rollout(config, steps, seed, enabled, folder))
                row["files"] = {p.name: t6.file_sha(p) for p in folder.glob("*.csv")}
                t6.write_json(receipt, row)
                done += 1
            print(case, seed, tag, row["score"], row["diagnostics"], flush=True)
            if enabled:
                pairs.append(paired(base[i], row))
            else:
                base.append(row)
        if not enabled:
            table = pd.DataFrame([dict(case=r["case"], seed=r["seed"], **m) for r in base for m in r["detector"]])
            table.to_csv(out / f"{stage}_detector.csv", index=False)
            print("Đo nền trước can thiệp", table.to_string(index=False), flush=True)
            summary(out, stage, base, [], False)
    summary(out, stage, base, pairs, True)
    print("So sánh ghép cặp", aggregate(pairs), flush=True)


if __name__ == "__main__":
    stage, limit, out, starter, source, token = sys.argv[1:]
    run(stage, int(limit), Path(out), Path(starter), Path(source), token)
