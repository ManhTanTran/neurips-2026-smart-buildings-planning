"""Chạy pilot residual PPO ba seed chỉ trên D2 sau khi zero residual đạt."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import time

import numpy as np
import yaml
from smart_buildings import evaluate

from ppo_numpy import (
    Adam, Sample, advantages, load_training_checkpoint, sample_residual,
    save_training_checkpoint, update_batch,
)
from residual_env import ResidualEnv
from residual_policy import EntityEncoder, SharedResidualNetwork
from validate_residual_wrapper import ROOT, STARTER, factory_for

from evaluate_iteration2 import FULL_STEPS, SPLIT, check_runtime, read_json, run_lock, sha256, utc_now
from run_hybrid import append_event, atomic_json


def allocate_budget(limit, seeds):
    if len(seeds) != 3 or len(set(seeds)) != 3 or not 3 <= limit <= 100_000:
        raise ValueError("Pilot cần ba seed khác nhau, tổng tối đa 100.000 transition.")
    each, extra = divmod(limit, len(seeds))
    return {seed: each + int(i < extra) for i, seed in enumerate(seeds)}


def rollout_window(env, encoder, network, optimizer, rng, cfg, count):
    samples, values, rewards, done = [], [], [], []
    for _ in range(count):
        batch = encoder.encode(env.observation, env.base_action)
        latent, residual, logp = sample_residual(network, batch, rng, cfg["latent_std"])
        values.append(network.value(batch))
        _, reward, terminated, truncated, _ = env.step(residual)
        samples.append(Sample(batch, latent, logp))
        rewards.append(float(reward))
        done.append(bool(terminated or truncated))
        if done[-1]:
            break
    # A batch boundary before episode end bootstraps from the current state.
    # For the fixed simulator horizon, terminated or truncated ends its return.
    bootstrap = 0 if done[-1] else network.value(encoder.encode(env.observation, env.base_action))
    advantage, returns = advantages(
        np.asarray(rewards) * cfg["reward_scale"], values, done, bootstrap, cfg["gamma"], cfg["gae_lambda"]
    )
    diagnostics = update_batch(network, optimizer, rng, samples, advantage, returns, cfg)
    return len(rewards), float(sum(rewards)), done[-1], diagnostics


def train_scenario(config_path, policy_id, definition, network, optimizer, rng, cfg, budget):
    previous = Path.cwd()
    os.chdir(STARTER)
    raw = None
    start = time.perf_counter()
    try:
        raw = evaluate.load_hybrid_environment(config_path)
        raw.metrics_path = None
        raw._metrics_path = None
        raw._occupancy_normalization_constant = 125.0
        spec = raw.action_spec()
        meta = evaluate.create_building_meta_data(raw, config_path.parent)
        encoder = EntityEncoder(meta)
        env = ResidualEnv(raw, spec, factory_for(policy_id, definition, meta, spec), limit=network.limit)
        env.reset()
        transitions = 0
        reward_sum = 0.0
        batch_log = []
        while transitions < budget:
            seen, reward, done, diagnostic = rollout_window(
                env, encoder, network, optimizer, rng, cfg, min(cfg["rollout_batch"], budget - transitions)
            )
            transitions += seen
            reward_sum += reward
            batch_log.append(diagnostic)
            if done and transitions != budget:
                raise ValueError(f"Episode kết thúc sớm tại {transitions}/{budget}.")
        return {
            "transitions": transitions, "raw_reward_sum": reward_sum,
            "batch_count": len(batch_log), "maximum_gradient_norm": max(x["maximum_gradient_norm"] for x in batch_log),
            "mean_clipped_fraction": float(np.mean([x["clipped_fraction"] for x in batch_log])),
            "wall_seconds": time.perf_counter() - start,
        }
    finally:
        if raw is not None:
            raw.close()
        os.chdir(previous)


def validate_zero(receipt, locked_hash):
    if receipt.get("status") != "PASS" or receipt.get("locked_base_sha256") != locked_hash:
        raise ValueError("Cần gate zero residual PASS đúng controller nền.")
    rows = receipt.get("cases", [])
    if len(rows) != 2 or len({(x["zones"], x["ahus"]) for x in rows}) != 2:
        raise ValueError("Zero residual cần hai topology khác nhau.")
    if any(
        x["steps"] != FULL_STEPS or x["status"] != "PASS" or len(x["action_sha256"]) != 64
        or not 0 <= x["max_trace_delta"] <= 1e-7 or not 0 <= x["total_reward_delta"] <= 1e-7
        for x in rows
    ):
        raise ValueError("Gate zero residual chưa có đủ bằng chứng.")


def verify_config(directory, receipt, scenario):
    folder = directory / scenario
    for name, value in receipt["scenarios"][scenario].items():
        if sha256(folder / name) != value:
            raise ValueError(f"SHA-256 kịch bản train đã đổi: {scenario}/{name}")
    return folder / "config.gin"


def train_seed(out, seed, budget, d2, directory, receipt, lock, runtime_identity, cfg):
    folder = out / f"seed_{seed}"
    checkpoint = folder / "training_checkpoint.npz"
    identity = {**runtime_identity, "seed": seed, "budget": budget}
    if checkpoint.is_file():
        model, optimizer, rng, ledger = load_training_checkpoint(checkpoint, identity)
    else:
        model = SharedResidualNetwork(seed=seed, hidden=cfg["hidden"], limit=cfg["residual_limit"])
        optimizer = Adam(model.parameters)
        rng = np.random.default_rng(seed)
        ledger = {"episodes": [], "transitions": 0}
    order = np.random.default_rng(seed).permutation(len(d2))
    while ledger["transitions"] < budget:
        i = len(ledger["episodes"])
        scenario = d2[int(order[i % len(order)])]
        steps = min(FULL_STEPS, budget - ledger["transitions"])
        path = verify_config(directory, receipt, scenario)
        events = folder / "events.jsonl"
        append_event(events, {"event": "started", "time": utc_now(), "scenario": scenario, "transitions": steps})
        print(f"PPO seed {seed}: {scenario}, {steps} bước.", flush=True)
        result = train_scenario(path, lock["policy_id"], lock["policy"], model, optimizer, rng, cfg, steps)
        ledger["episodes"].append({"scenario": scenario, **result})
        ledger["transitions"] += result["transitions"]
        save_training_checkpoint(checkpoint, model, optimizer, rng, identity, ledger)
        append_event(events, {"event": "checkpointed", "time": utc_now(), "scenario": scenario, **result})
    weights = folder / "residual_model.npz"
    model.save(weights)
    return {"seed": seed, "transitions": ledger["transitions"], "weight_sha256": sha256(weights),
            "weights": str(weights), "episodes": ledger["episodes"]}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--locked-base", type=Path, required=True)
    parser.add_argument("--zero-check", type=Path, required=True)
    parser.add_argument("--scenario-root", type=Path, required=True)
    parser.add_argument("--scenario-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-transitions", type=int, default=100_000)
    args = parser.parse_args()
    check_runtime()
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    if args.max_transitions != cfg["max_transitions"] or cfg["training_split"] != "D2":
        raise ValueError("Pilot phải dùng đúng ngân sách đã khóa và chỉ train D2.")
    budgets = allocate_budget(args.max_transitions, cfg["seeds"])
    lock = read_json(args.locked_base)
    locked_hash = sha256(args.locked_base)
    validate_zero(read_json(args.zero_check), locked_hash)
    split_hash = sha256(SPLIT)
    if split_hash != SPLIT.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("SHA-256 split đã khóa không khớp.")
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
    d2 = split["splits"]["D2"]["pairs"]
    receipt = read_json(args.scenario_receipt)
    if receipt["split_sha256"] != split_hash or receipt["group"] != "D2" or set(d2) != set(receipt["scenarios"]):
        raise ValueError("Biên bản sinh kịch bản train không khớp D2.")
    paths = [Path(__file__).with_name(n) for n in (
        "train_residual_ppo.py", "ppo_numpy.py", "residual_env.py", "residual_policy.py", "validate_residual_wrapper.py",
    )]
    identity = {
        "config_sha256": sha256(args.config), "locked_base_sha256": locked_hash,
        "zero_check_sha256": sha256(args.zero_check), "split_sha256": split_hash,
        "scenario_receipt_sha256": sha256(args.scenario_receipt),
        "source_sha256": {p.name: sha256(p) for p in paths},
    }
    out = args.output.resolve()
    with run_lock(out / "run.lock"):
        results = [
            train_seed(out, seed, budget, d2, args.scenario_root.resolve(), receipt, lock, identity, cfg)
            for seed, budget in budgets.items()
        ]
        total = sum(row["transitions"] for row in results)
        if total != cfg["max_transitions"]:
            raise ValueError("Tổng transition pilot lệch ngân sách.")
        atomic_json(out / "training_results.json", {"identity": identity, "seeds": results, "transitions": total})
        print(f"Đã fit ba seed, tổng {total} transition; cần chạy gate D3.", flush=True)


if __name__ == "__main__":
    main()
