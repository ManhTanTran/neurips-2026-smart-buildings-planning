import numpy as np
import pytest

from train_rc_dynamics import MODELS, fit_bounded, roll_forward, six_step_gate


def test_bounded_regression_recovers_known_parameters_and_clamps_unphysical_values():
    rng = np.random.default_rng(123)
    x = np.column_stack([rng.normal(size=(250, 3)), np.ones(250)])
    good = np.array([.08, .62, .03, -.015])
    bounds = ([0, 0, 0, -.2], [.25, 2, .25, .2])
    np.testing.assert_allclose(fit_bounded(x, x @ good, *bounds), good, rtol=1e-9, atol=1e-9)
    bad = np.array([-.3, 3.4, .66, .3])
    fitted = fit_bounded(x, x @ bad, *bounds)
    assert np.isfinite(fitted).all()
    assert (fitted >= bounds[0]).all()
    assert (fitted <= bounds[1]).all()


def test_rollout_uses_predicted_zone_state_not_future_logged_zone_state():
    true_but_hidden = np.array([[390.]])
    state = np.array([[300.]])
    context = (
        true_but_hidden, np.array([[280.]]), np.array([[290.]]),
        np.ones((1, 1)), np.array([340.]), np.zeros((1, 1)),
    )
    fn = lambda values: values @ np.array([.1, 0, 0, 0])
    nxt = roll_forward(context, state, fn)
    np.testing.assert_allclose(nxt, [[298.]])
    np.testing.assert_allclose(roll_forward(context, nxt, fn), [[296.2]])


def test_gate_cannot_pass_if_one_fold_or_physical_range_fails():
    values = dict(zip(MODELS, (1., .8, .5, .75), strict=True))
    rows = [
        {"fold": fold, "horizon_steps": 6, "model": model, "mae_k": value,
         "physically_bounded": fold == "a" or model != "bounded_rc"}
        for fold in ("a", "b") for model, value in values.items()
    ]
    gates = six_step_gate(rows, .05)
    assert gates["a"]["pass"]
    assert not gates["b"]["pass"]
    assert gates["b"]["mean_six_step_mae_k"]["bounded_rc"] == pytest.approx(.75)
