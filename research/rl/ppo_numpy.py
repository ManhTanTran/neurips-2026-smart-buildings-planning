"""PPO với Gaussian bị chặn bằng tanh, cho actor theo topology."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from uuid import uuid4

import numpy as np

from residual_policy import GROUPS, SharedResidualNetwork


def gaussian_logp(latent, means, std):
    z = (np.asarray(latent, dtype=float) - means) / std
    return float(np.sum(-.5 * z**2 - np.log(std * np.sqrt(2 * np.pi))))


def sample_residual(network, batch, rng, std):
    logits = network.action_logits(batch)
    latent = rng.normal(logits, std).astype(np.float32)
    residual = (network.limit * np.tanh(latent)).astype(np.float32)
    return latent, residual, gaussian_logp(latent, logits, std)


def advantages(rewards, values, done, bootstrap, gamma, gae_lambda):
    rewards = np.asarray(rewards, dtype=float)
    values = np.asarray(values, dtype=float)
    done = np.asarray(done, dtype=bool)
    if rewards.shape != values.shape or done.shape != values.shape or not (
        np.isfinite(rewards).all() and np.isfinite(values).all() and np.isfinite(bootstrap)
    ):
        raise ValueError("Rollout PPO có shape sai hoặc NaN.")
    gae = 0.0
    adv = np.zeros_like(rewards)
    for i in range(len(rewards) - 1, -1, -1):
        next_value = bootstrap if i == len(rewards) - 1 else values[i + 1]
        active = not done[i]
        td = rewards[i] + gamma * next_value * active - values[i]
        gae = td + gamma * gae_lambda * active * gae
        adv[i] = gae
    return adv, adv + values


@dataclass(frozen=True)
class Sample:
    features: object
    latent: np.ndarray
    old_logp: float


def layer_backprop(params, group, rows, d_output, gradient):
    rows = np.atleast_2d(rows).astype(float, copy=False)
    delta = np.atleast_2d(d_output)
    hidden = np.tanh(rows @ params[f"{group}_w1"] + params[f"{group}_b1"])
    grad_hidden = (delta @ params[f"{group}_w2"].T) * (1 - hidden**2)
    gradient[f"{group}_w2"] += hidden.T @ delta
    gradient[f"{group}_b2"] += delta.sum(axis=0)
    gradient[f"{group}_w1"] += rows.T @ grad_hidden
    gradient[f"{group}_b1"] += grad_hidden.sum(axis=0)


def loss_and_gradient(network, samples, advantage, returns, *, std, epsilon, value_weight):
    if not samples or len(samples) != len(advantage) or len(samples) != len(returns):
        raise ValueError("Minibatch PPO thiếu nhãn.")
    if any(not np.isfinite(v).all() for v in (advantage, returns)) or not 0 < epsilon < 1 or not std > 0:
        raise ValueError("Tham số hoặc nhãn PPO không hợp lệ.")
    params = network.parameters
    gradients = {name: np.zeros_like(value, dtype=float) for name, value in params.items()}
    loss = 0.0
    clipped = 0
    for sample, a, target in zip(samples, advantage, returns, strict=True):
        entity = sample.features
        means = network.action_logits(entity).astype(float)
        # The tanh Jacobian cancels in the ratio for the same latent sample.
        log_ratio = gaussian_logp(sample.latent, means, std) - sample.old_logp
        if not np.isfinite(log_ratio) or abs(log_ratio) > 40:
            raise ValueError("Log-ratio PPO không hữu hạn hoặc quá xa policy thu thập.")
        ratio = np.exp(log_ratio)
        clip_ratio = np.clip(ratio, 1 - epsilon, 1 + epsilon)
        loss -= min(ratio * a, clip_ratio * a)
        if (a >= 0 and ratio > 1 + epsilon) or (a < 0 and ratio < 1 - epsilon):
            clipped += 1
        else:
            d_means = -a * ratio * (sample.latent - means) / (std**2)
            for group in GROUPS:
                layer_backprop(params, group, entity.features[group], d_means[entity.slots[group]], gradients)
        critic_features = entity.critic_features()
        value = float(network.forward_group("critic", critic_features)[0])
        residual = value - target
        loss += value_weight * residual**2
        layer_backprop(params, "critic", critic_features, np.array([2 * value_weight * residual]), gradients)
    n = len(samples)
    return float(loss / n), {k: v / n for k, v in gradients.items()}, clipped / n


class Adam:
    def __init__(self, parameters):
        self.first = {k: np.zeros_like(v) for k, v in parameters.items()}
        self.second = {k: np.zeros_like(v) for k, v in parameters.items()}
        self.step = 0

    def update(self, parameters, gradients, *, rate, max_norm):
        if set(gradients) != set(parameters) or not all(np.isfinite(g).all() for g in gradients.values()):
            raise ValueError("Gradient PPO sai cấu trúc hoặc NaN.")
        norm = np.sqrt(sum(np.sum(g**2) for g in gradients.values()))
        if not np.isfinite(norm):
            raise ValueError("Norm gradient PPO không hữu hạn.")
        factor = min(1.0, max_norm / max(norm, 1e-12))
        self.step += 1
        corrected_rate = rate * np.sqrt(1 - .999**self.step) / (1 - .9**self.step)
        for key, parameter in parameters.items():
            g = gradients[key] * factor
            self.first[key] *= .9
            self.first[key] += .1 * g
            self.second[key] *= .999
            self.second[key] += .001 * g**2
            parameter -= corrected_rate * self.first[key] / (np.sqrt(self.second[key]) + 1e-8)
        if not all(np.isfinite(x).all() for x in parameters.values()):
            raise ValueError("Tham số PPO không hữu hạn sau update.")
        return float(norm)


def update_batch(network, optimizer, rng, samples, advantage, returns, config):
    mean = np.mean(advantage)
    stddev = max(float(np.std(advantage)), 1e-8)
    advantage = (advantage - mean) / stddev
    losses, clip_fractions, norms = [], [], []
    for _ in range(config["epochs"]):
        order = rng.permutation(len(samples))
        for offset in range(0, len(samples), config["minibatch"]):
            ids = order[offset:offset + config["minibatch"]]
            loss, gradient, clipped = loss_and_gradient(
                network, [samples[i] for i in ids], advantage[ids], returns[ids],
                std=config["latent_std"], epsilon=config["clip_epsilon"], value_weight=config["value_weight"],
            )
            if not np.isfinite(loss):
                raise ValueError("Loss PPO không hữu hạn.")
            norms.append(optimizer.update(
                network.parameters, gradient, rate=config["learning_rate"], max_norm=config["max_grad_norm"],
            ))
            losses.append(loss)
            clip_fractions.append(clipped)
    return {"loss": float(np.mean(losses)), "clipped_fraction": float(np.mean(clip_fractions)),
            "maximum_gradient_norm": max(norms)}


def save_training_checkpoint(path, network, optimizer, rng, identity, ledger):
    """Ghi model, Adam, RNG và ledger từ cùng một ranh giới episode."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    path.parent.mkdir(parents=True, exist_ok=True)
    state = {
        "schema_version": 1, "hidden": network.hidden, "limit": network.limit,
        "optimizer_step": optimizer.step, "rng_state": rng.bit_generator.state,
        "identity": identity, "ledger": ledger,
    }
    try:
        with tmp.open("wb") as stream:
            np.savez_compressed(
                stream, state=json.dumps(state, ensure_ascii=False, allow_nan=False),
                **{f"parameter_{k}": v for k, v in network.parameters.items()},
                **{f"first_{k}": v for k, v in optimizer.first.items()},
                **{f"second_{k}": v for k, v in optimizer.second.items()},
            )
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def load_training_checkpoint(path, identity):
    with np.load(path, allow_pickle=False) as data:
        state = json.loads(str(data["state"]))
        if state["schema_version"] != 1 or state["identity"] != identity:
            raise ValueError("Checkpoint khác run, cấu hình hoặc base đã khóa.")
        network = SharedResidualNetwork(hidden=state["hidden"], limit=state["limit"])
        optimizer = Adam(network.parameters)
        for prefix, addressed in (("parameter", network.parameters), ("first", optimizer.first),
                                  ("second", optimizer.second)):
            for key, template in addressed.items():
                raw = data[f"{prefix}_{key}"]
                if raw.shape != template.shape or not np.isfinite(raw).all():
                    raise ValueError(f"Checkpoint chứa giá trị sai cho {prefix}/{key}.")
                addressed[key] = raw.astype(np.float32, copy=True)
        optimizer.step = int(state["optimizer_step"])
        if optimizer.step < 0:
            raise ValueError("Optimizer step không hợp lệ.")
        rng = np.random.default_rng()
        rng.bit_generator.state = state["rng_state"]
    return network, optimizer, rng, state["ledger"]
