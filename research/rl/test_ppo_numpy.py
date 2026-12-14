import numpy as np
import pytest

from ppo_numpy import (
    Adam, Sample, advantages, load_training_checkpoint, loss_and_gradient,
    sample_residual, save_training_checkpoint, update_batch,
)
from residual_policy import EntityBatch, INPUTS, SharedResidualNetwork


def batch_fixture(seed=9):
    rng = np.random.default_rng(seed)
    features = {group: rng.normal(size=(1, width)).astype(np.float32) for group, width in INPUTS.items()}
    return EntityBatch(
        features, {"zone": np.array([[0, 1]]), "ahu": np.array([[2, 3, 4]]), "plant": np.array([[5, 6]])}, 7
    )


def test_gae_respects_done_and_bootstrap_cut_points():
    adv, ret = advantages([1, 2, 3], [0, 0, 0], [False, True, False], 5, .5, 1)
    np.testing.assert_allclose(adv, [2, 2, 5.5])
    np.testing.assert_array_equal(ret, adv)
    with pytest.raises(ValueError, match="NaN"):
        advantages([np.nan], [1], [True], 0, .5, 1)


def test_analytic_gradient_matches_finite_difference_for_actor_and_critic():
    network = SharedResidualNetwork()
    batch = batch_fixture()
    latent, residual, logp = sample_residual(network, batch, np.random.default_rng(1), .35)
    assert np.abs(residual).max() <= network.limit
    sample = Sample(batch, latent, logp)
    parameters = {"std": .35, "epsilon": .2, "value_weight": .5}
    _, derivative, _ = loss_and_gradient(network, [sample], [.7], [.2], **parameters)
    for key, index in (("zone_w2", (0, 0)), ("critic_w2", (1, 0))):
        eps = 1e-3
        network.parameters[key][index] = +eps
        upper, *_ = loss_and_gradient(network, [sample], [.7], [.2], **parameters)
        network.parameters[key][index] = -eps
        lower, *_ = loss_and_gradient(network, [sample], [.7], [.2], **parameters)
        network.parameters[key][index] = 0
        assert derivative[key][index] == pytest.approx((upper - lower) / (2*eps), abs=3e-5)


def test_training_checkpoint_resumes_model_optimizer_and_random_state(tmp_path):
    identity = {"config": "sha", "split": "sha_split", "seed": 11}
    config = {"epochs": 2, "minibatch": 2, "latent_std": .35, "clip_epsilon": .2, "value_weight": .5,
              "learning_rate": .0003, "max_grad_norm": .5}
    batch = batch_fixture()
    rng = np.random.default_rng(11)
    model = SharedResidualNetwork(seed=11)
    optimizer = Adam(model.parameters)
    samples = [Sample(batch, latent, logp) for latent, _, logp in
               [sample_residual(model, batch, rng, .35) for _ in range(4)]]
    a, r = np.array([1, 2, 3, -1]), np.array([.2, .4, .6, -.2])
    update_batch(model, optimizer, rng, samples, a, r, config)
    path = tmp_path / "checkpoint.npz"
    save_training_checkpoint(path, model, optimizer, rng, identity, {"transitions": 8640})
    restarted, opt_restarted, rng_restarted, ledger = load_training_checkpoint(path, identity)
    assert ledger == {"transitions": 8640}
    assert update_batch(model, optimizer, rng, samples, a, r, config) == update_batch(
        restarted, opt_restarted, rng_restarted, samples, a, r, config
    )
    for key in model.parameters:
        np.testing.assert_array_equal(model.parameters[key], restarted.parameters[key])
    with pytest.raises(ValueError, match="Checkpoint khác"):
        load_training_checkpoint(path, {**identity, "seed": 13})


def test_pilot_budget_and_rollout_window_are_deterministic():
    from types import SimpleNamespace
    from train_residual_ppo import allocate_budget, rollout_window, validate_zero

    assert allocate_budget(100_000, [11, 23, 47]) == {11: 33334, 23: 33333, 47: 33333}
    with pytest.raises(ValueError, match="100.000"):
        allocate_budget(100_001, [11, 23, 47])
    with pytest.raises(ValueError, match="gate zero"):
        validate_zero({"status": "PASS", "locked_base_sha256": "other"}, "expected")
    config = {
        "latent_std": .35, "reward_scale": 10, "gamma": .99, "gae_lambda": .95, "epochs": 3,
        "minibatch": 2, "clip_epsilon": .2, "value_weight": .5,
        "learning_rate": .0003, "max_grad_norm": .5,
    }
    batch = batch_fixture()
    encoder = SimpleNamespace(encode=lambda obs, base: batch)

    class ToyEnvironment:
        def __init__(self):
            self.observation = 0
            self.base_action = {}
            self.log = []

        def step(self, residual):
            self.log.append(residual.copy())
            self.observation += 1
            return self.observation, -0.1 * self.observation, False, self.observation == 3, {}

    left_env, right_env = ToyEnvironment(), ToyEnvironment()
    left, right = SharedResidualNetwork(), SharedResidualNetwork()
    a = rollout_window(left_env, encoder, left, Adam(left.parameters), np.random.default_rng(11), config, 10)
    b = rollout_window(right_env, encoder, right, Adam(right.parameters), np.random.default_rng(11), config, 10)
    assert a == b and a[0] == 3 and a[2] is True
    np.testing.assert_array_equal(left_env.log, right_env.log)
