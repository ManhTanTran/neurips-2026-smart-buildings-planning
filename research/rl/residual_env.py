"""Bọc controller nền bằng residual liên tục có giới hạn."""

from __future__ import annotations

from hashlib import sha256
from math import isfinite

import numpy as np


class ResidualAction:
    """Giữ nguyên action rời rạc và giới hạn phần bù cho action liên tục."""

    def __init__(self, spec, limit=.10):
        if not isfinite(limit) or not 0 < limit <= 1:
            raise ValueError("Biên residual phải lớn hơn 0 và không quá 1.")
        self.limit = float(limit)
        self.low = {key: np.asarray(spec[key].low) for key in ("continuous_action", "discrete_action")}
        self.high = {key: np.asarray(spec[key].high) for key in self.low}
        self.shape = tuple(spec["continuous_action"].shape)
        for key in self.low:
            if not (np.isfinite(self.low[key]).all() and np.isfinite(self.high[key]).all()):
                raise ValueError(f"Bounds không hữu hạn: {key}.")

    def checked(self, action):
        if set(action) != set(self.low):
            raise ValueError("Action sai cấu trúc continuous/discrete.")
        values = {}
        for key in self.low:
            value = np.asarray(action[key])
            if value.shape != self.low[key].shape or not np.isfinite(value).all():
                raise ValueError(f"Action sai shape hoặc không hữu hạn: {key}.")
            if np.any(value < self.low[key]) or np.any(value > self.high[key]):
                raise ValueError(f"Action nền vượt bounds: {key}.")
            if key == "discrete_action" and np.any(value != np.rint(value)):
                raise ValueError("Action rời rạc phải là số nguyên.")
            values[key] = value.astype(np.int32 if key == "discrete_action" else np.float32, copy=True)
        return values

    def apply(self, base_action, residual):
        result = self.checked(base_action)
        delta = np.asarray(residual, dtype=np.float32)
        if delta.shape != self.shape or not np.isfinite(delta).all():
            raise ValueError("Residual sai shape hoặc không hữu hạn.")
        if np.any(delta):
            key = "continuous_action"
            delta = np.clip(delta, -self.limit, self.limit)
            result[key] = np.clip(result[key] + delta, self.low[key], self.high[key]).astype(np.float32)
        return result


class ResidualPolicy:
    """Adapter inference cho policy nhận quan sát theo interface chính thức."""

    def __init__(self, base, spec, actor=None, *, limit=.10):
        self.base = base
        self.actor = actor
        self.contract = ResidualAction(spec, limit)

    def get_action(self, observation):
        base = self.base.get_action(observation)
        delta = (
            np.zeros(self.contract.shape, dtype=np.float32)
            if self.actor is None else self.actor(observation, base)
        )
        return self.contract.apply(base, delta)

    def reset(self):
        if callable(reset := getattr(self.base, "reset", None)):
            reset()
        if callable(reset := getattr(self.actor, "reset", None)):
            reset()


class ZeroResidualMismatch(ValueError):
    """Action hoặc rollout residual 0 khác controller nền đã xác minh."""


class ResidualEnv:
    """Env nhận phần bù thay vì action cuối, với base mới cho mỗi episode.

    Backend có thể là env chính thức hoặc SimulationTracker adapter có cùng
    reset/step contract. Không cập nhật policy nền hơn một lần mỗi bước.
    """

    def __init__(self, backend, spec, base_factory, *, limit=.10, equivalence=False):
        self.backend = backend
        self.contract = ResidualAction(spec, limit)
        self.base_factory = base_factory
        self.equivalence = equivalence
        self._done = True

    def reset(self, **kwargs):
        obs, info = self.backend.reset(**kwargs)
        self.base = self.base_factory()
        self.oracle = self.base_factory() if self.equivalence else None
        self.observation = obs
        self._done = False
        self.steps = 0
        self.action_digest = sha256()
        self.base_action = self.contract.checked(self.base.get_action(obs))
        return obs, info

    def step(self, residual):
        if self._done:
            raise RuntimeError("Cần reset env trước khi gọi step.")
        final = self.contract.apply(self.base_action, residual)
        if self.oracle is not None:
            reference = self.contract.checked(self.oracle.get_action(self.observation))
            if any(not np.array_equal(final[key], reference[key]) for key in final):
                raise ZeroResidualMismatch(f"Action residual 0 khác controller nền ở bước {self.steps}.")
        for key in ("continuous_action", "discrete_action"):
            self.action_digest.update(final[key].tobytes())
        obs, reward, terminated, truncated, info = self.backend.step(final)
        if not isfinite(reward):
            raise ValueError("Reward không hữu hạn.")
        self.steps += 1
        self._done = bool(terminated or truncated)
        self.observation = obs
        self.base_action = None if self._done else self.contract.checked(self.base.get_action(obs))
        return obs, reward, terminated, truncated, info

    def close(self):
        if callable(close := getattr(self.backend, "close", None)):
            close()
