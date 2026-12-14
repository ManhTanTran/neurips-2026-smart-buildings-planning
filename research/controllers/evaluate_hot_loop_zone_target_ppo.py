"""Huấn luyện PPO dịch mục tiêu phòng và so điểm với Hot Loop gốc."""

import argparse
import csv
import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path

import numpy as np

import evaluate_hot_loop_flow_return as previous
from hot_loop_zone_target_ppo import ZoneTargetHead

ROOT, STARTER = previous.ROOT, previous.STARTER
sys.path[:0] = [str(STARTER), str(ROOT / "research/rl")]
from ppo_numpy import advantages

TRAIN = ("building_train_7/fairbanks_7", "building_train_5/phoenix_1")
TEST = previous.SCREEN
ROUNDS = 3
STEPS = 576
CACHE = ROOT / "experiments/controllers/hot-loop-zone-target-ppo"
REPORT = ROOT / "reports/controllers/hot_loop_zone_target_ppo"
ACTOR = REPORT / "actor.json"
if {s.split("/")[0] for s in TRAIN} & {s.split("/")[0] for s in TEST}:
    raise ValueError("Tòa nhà huấn luyện trùng bộ kiểm định.")


def full_path(case, label):
    return CACHE / case / (label + ".npz")


def collect(case, label):
    from smart_buildings import evaluate
    os.chdir(STARTER)
    random.seed(1701)
    np.random.seed(1701)
    base, _ = previous.policy_classes()

    class Candidate(ZoneTargetHead, base):
        pass

    scenario = STARTER / "smart_buildings/training_scenarios" / case
    env = evaluate.load_hybrid_environment(scenario / "config.gin")
    env.metrics_path = None
    env._occupancy_normalization_constant = 125.
    meta, spec = evaluate.create_building_meta_data(env, scenario), env.action_spec()
    is_base = label == "baseline"
    variant = base if is_base else Candidate
    policy = variant(meta, spec)
    if is_base:
        zero = Candidate(meta, spec)
        zero.configure_head(np.zeros(4))
    else:
        weights = json.loads(ACTOR.read_text(encoding="utf-8"))["weights"]
        seed = (1701 + 13*int(label[5:]) + TRAIN.index(case)) if label.startswith("train") else None
        policy.configure_head(weights, None if seed is None else np.random.default_rng(seed))
    obs, _ = env.reset()
    initial_sha = hashlib.sha256(np.asarray(obs).tobytes()).hexdigest()
    actions, occupancy = hashlib.sha256(), hashlib.sha256()
    rewards, parts, effects, scheduled = [], [], [], []
    start = env.building.current_timestamp
    for step in range(STEPS):
        before = 0 if is_base else policy.adjusted_steps
        scheduled.append(bool(obs[policy.comfort_now_index] > .5 and obs[policy.occupancy_index] > 0))
        action = evaluate.validate_action(policy.get_action(obs), spec)
        if is_base and step < 144:
            neutral = zero.get_action(obs)
            assert all(np.array_equal(neutral[k], a) for k, a in action.items())
        for k, a in action.items():
            assert np.isfinite(a).all() and (a >= spec[k].low).all() and (a <= spec[k].high).all()
            actions.update(a.tobytes())
        obs, reward, done, trunc, _ = env.step(action)
        _, r = env.get_reward_info_and_response()
        component = previous.WEIGHTS * [-r.normalized_productivity_regret, r.normalized_energy_cost,
                                        r.normalized_carbon_emission]
        assert np.isclose(component.sum(), -reward, atol=1e-8, rtol=1e-6) and not (done or trunc)
        rewards.append(float(reward))
        parts.append(component)
        effects.append(0 if is_base else policy.adjusted_steps-before)
        occupancy.update(np.float64(r.total_occupancy).tobytes())
    assert (env.building.current_timestamp - start).total_seconds() == STEPS*300
    record = dict(rewards=rewards, parts=parts, effects=effects, scheduled=scheduled, initial=initial_sha,
                  occupancy=occupancy.hexdigest(), actions=actions.hexdigest(),
                  config_sha=hashlib.sha256((scenario / "config.gin").read_bytes()).hexdigest())
    if not is_base:
        features, latent, mean = zip(*policy.head_blocks)
        record.update(features=features, latent=latent, mean=mean, weights=weights)
    path = full_path(case, label)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **record)
    tmp.replace(path)
    print(f"Hoàn tất {case}, {label}, {STEPS} bước.", flush=True)


def episode(case, label):
    subprocess.run([sys.executable, "-X", "utf8", __file__, "--case", case, "--label", label], check=True)
    with np.load(full_path(case, label)) as data:
        return dict(data)


def write_actor(weights, history):
    REPORT.mkdir(parents=True, exist_ok=True)
    record = dict(weights=weights.tolist(), train=TRAIN, training_history=history,
                  seed=1701, std=ZoneTargetHead.std, limit_k=ZoneTargetHead.limit_k,
                  steps=STEPS, base_sha=previous.BASE_SHA,
                  head_sha=hashlib.sha256(Path(__file__).with_name("hot_loop_zone_target_ppo.py").read_bytes()).hexdigest())
    ACTOR.write_text(json.dumps(record, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")


def fit():
    controls = {s:episode(s, "baseline") for s in TRAIN}
    weights, critic = np.zeros(4), np.zeros(4)
    history = []
    write_actor(weights, history)
    for iteration in range(ROUNDS):
        X, latents, means, adv, targets, active = [], [], [], [], [], []
        for case in TRAIN:
            run = episode(case, "train" + str(iteration))
            base = controls[case]
            assert all(run[key] == base[key] for key in ("occupancy", "initial", "config_sha"))
            assert np.array_equal(run["weights"], weights)
            features = run["features"]
            # Trừ reward nền cùng thời điểm; chuỗi đối chứng độc lập với action của actor.
            reward = 1000 * (run["rewards"]-base["rewards"]).reshape(-1, 6).mean(axis=1)
            terminal = np.zeros(len(features), dtype=bool)
            terminal[-1] = True  # Bài toán pilot là một cửa sổ hữu hạn 48 giờ.
            a, target = advantages(reward, features @ critic, terminal, 0., .98, .95)
            X.append(features)
            latents.append(run["latent"])
            means.append(run["mean"])
            adv.append(a)
            targets.append(target)
            active.append(run["scheduled"].reshape(-1,6).any(axis=1))
        x, z, old, a, target, mask = map(np.concatenate, (X, latents, means, adv, targets, active))
        critic = np.linalg.solve(x.T@x + np.eye(4)*.1, x.T@target)
        x, z, old, a = x[mask], z[mask], old[mask], a[mask]
        assert len(a) > 10 and np.allclose(x@weights, old)
        a = (a-a.mean())/(a.std()+1e-8)
        # Cùng latent Gaussian trước tanh, Jacobian triệt tiêu trong tỷ số PPO.
        var = ZoneTargetHead.std**2
        for _ in range(8):
            mu = x@weights
            ratio = np.exp(((z-old)**2-(z-mu)**2)/(2*var))
            keep = ((a>=0) & (ratio<1.2)) | ((a<0) & (ratio>.8))
            gradient = x.T@(a*ratio*(z-mu)/var*keep)/len(a)
            weights += .04 * gradient
        history.append(dict(round=iteration+1, active_blocks=len(a),weights=weights.tolist()))
        write_actor(weights, history)
        print(f"Vòng PPO {iteration+1}/{ROUNDS}: {len(a)} quyết định có tác động.", flush=True)


def score():
    rows = []
    weights = json.loads(ACTOR.read_text(encoding="utf-8"))["weights"]
    for case in TEST:
        run = episode(case, "test")
        base = json.loads(previous.output_path(case, "base", STEPS).read_text(encoding="utf-8"))
        assert base["steps"] == STEPS and base["base_sha"] == previous.BASE_SHA
        assert np.array_equal(weights,run["weights"])
        assert str(run["occupancy"]) == base["occupancy_sha"] and str(run["initial"]) == base["initial_sha"]
        assert str(run["config_sha"]) == base["config_sha"] and base["case"] == case and base["variant"]=="base"
        row = dict(case=case, steps=STEPS, active_steps=int(run["effects"].sum()),
                   actions_differ=str(run["actions"])!=base["action_sha"])
        metrics = dict(zip(("comfort","energy","carbon"),run["parts"].mean(axis=0)))
        metrics["score"] = abs(run["rewards"].mean())
        for k, value in metrics.items():
            row["base_"+k], row["ppo_"+k], row["delta_"+k] = base[k], value, value-base[k]
        rows.append(row)
    with (REPORT / "pilot_48h.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print("Đã chấm xong bốn cặp kiểm định.", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--case")
    cli.add_argument("--label")
    opts = cli.parse_args()
    if opts.case:
        collect(opts.case, opts.label)
    else:
        fit()
        score()

