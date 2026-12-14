import numpy as np
import pytest

from prepare_rc_dataset import ROOT, check_arrays, load_json, split_folds, thermal_inputs, thermal_terms


def test_future_observation_cannot_change_current_regressors():
    path = ROOT / "experiments/model/dynamics-p6-v1/transitions/building_train_1/fairbanks_1.npz"
    meta = load_json(path.with_suffix(".json"))
    with np.load(path, allow_pickle=False) as data:
        obs, continuous, discrete = check_arrays(data, meta)
    locations = {key: i for i, key in enumerate(meta["feature_names"])}
    anchor = np.array([30, 50])
    expected = thermal_terms(thermal_inputs(obs, continuous, discrete, meta, locations, anchor))
    obs[anchor + 1] = -1000
    continuous[anchor + 1] = 1
    actual = thermal_terms(thermal_inputs(obs, continuous, discrete, meta, locations, anchor))
    np.testing.assert_array_equal(expected, actual)


def test_group_holdout_never_leaks_episode_or_group():
    episodes = [
        {"scenario": "a/cold", "building": "a", "station": "cold"},
        {"scenario": "b/cold", "building": "b", "station": "cold"},
        {"scenario": "a/hot", "building": "a", "station": "hot"},
        {"scenario": "b/hot", "building": "b", "station": "hot"},
    ]
    folds = split_folds(episodes, [
        {"id": "building", "held_out_building": "a"},
        {"id": "weather", "held_out_station": "cold"},
    ])
    assert folds["building"]["train"] == ["b/cold", "b/hot"]
    assert folds["weather"]["validation"] == ["a/cold", "b/cold"]
    with pytest.raises(ValueError, match="lặp episode"):
        split_folds(episodes + episodes[:1], [{"id": "x", "held_out_station": "hot"}])


def test_out_of_bounds_actions_are_rejected():
    data = {
        "obs": np.zeros((8641, 5), dtype=np.float32),
        "continuous_action": np.zeros((8640, 4), dtype=np.float32),
        "discrete_action": np.zeros((8640, 2), dtype=np.int32),
    }
    meta = {
        "observation_shape": [8641, 5], "continuous_action_shape": [8640, 4],
        "discrete_action_shape": [8640, 2],
    }
    data["continuous_action"][0, 0] = 1.02
    with pytest.raises(ValueError, match="ngoài miền"):
        check_arrays(data, meta)
