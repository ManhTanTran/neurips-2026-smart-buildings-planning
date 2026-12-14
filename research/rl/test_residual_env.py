from types import SimpleNamespace

import numpy as np
import pytest

from residual_env import ResidualAction, ResidualEnv, ResidualPolicy


def space(low, high):
    return SimpleNamespace(low=np.asarray(low), high=np.asarray(high), shape=(len(low),))


SPEC = {"continuous_action": space([-1, -1], [1, 1]), "discrete_action": space([0], [1])}


class Base:
    def __init__(self):
        self.step = 0

    def get_action(self, obs):
        self.step += 1
        return {"continuous_action": np.array([.99, float(obs[0]) / 10], dtype=np.float32),
                "discrete_action": np.array([self.step % 2], dtype=np.int32)}


class Backend:
    def __init__(self, terminate):
        self.terminate = terminate

    def reset(self):
        self.step_count = 0
        self.actions = []
        return np.array([0.]), {}

    def step(self, action):
        self.actions.append(action)
        self.step_count += 1
        done = self.step_count >= 2
        return np.array([self.step_count]), -self.step_count, done and self.terminate, done and not self.terminate, {}


@pytest.mark.parametrize("terminated", [True, False])
def test_zero_residual_preserves_action_reward_and_both_done_kinds(terminated):
    raw = Backend(terminated)
    env = ResidualEnv(raw, SPEC, Base, equivalence=True)
    env.reset()
    for step in range(2):
        _, reward, t, tr, _ = env.step([0, 0])
        assert reward == -(step + 1)
        expected = Base()
        expected.step = step
        for key, value in expected.get_action([step]).items():
            np.testing.assert_array_equal(raw.actions[-1][key], value)
    assert t == terminated
    assert tr != terminated
    with pytest.raises(RuntimeError, match="reset"):
        env.step([0, 0])
    old_digest = env.action_digest.hexdigest()
    env.reset()
    env.step([0, 0])
    env.step([0, 0])
    assert old_digest == env.action_digest.hexdigest()


def test_residual_changes_only_bounded_continuous_slots():
    wrapped = ResidualPolicy(Base(), SPEC, actor=lambda _obs, _base: np.array([1, -1]))
    action = wrapped.get_action(np.array([0.]))
    np.testing.assert_allclose(action["continuous_action"], [1., -.1])
    np.testing.assert_array_equal(action["discrete_action"], [1])
    contract = ResidualAction(SPEC)
    with pytest.raises(ValueError, match="không hữu hạn"):
        contract.apply(Base().get_action([0]), [np.nan, 0])


def test_equivalence_fails_when_residual_changes_a_command():
    env = ResidualEnv(Backend(True), SPEC, Base, equivalence=True)
    env.reset()
    with pytest.raises(ValueError, match="khác controller nền"):
        env.step([0., .02])
