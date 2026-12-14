import json
from pathlib import Path
import re

import numpy as np
import pytest

from residual_policy import EntityBatch, EntityEncoder, GROUPS, SharedResidualNetwork

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "experiments/model/dynamics-p6-v1/transitions"


def observation_and_action(scenario):
    path = DATA / (scenario + ".npz")
    raw = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    metadata = {
        **raw["action_indices"],
        "ahu_zone_assignments": raw["ahu_zone_assignments"],
        "observation_field_names": raw["feature_names"],
        "observation_normalization_metadata": raw["normalization"],
        "n_continuous_action": raw["continuous_action_shape"][1],
    }
    gin = (ROOT / "starter-kit/smart_buildings/training_scenarios" / scenario / "config.gin").read_text(encoding="utf-8")
    for key in ("time_zone", "morning_start_hour", "evening_start_hour"):
        metadata[key] = json.loads(re.search(fr"^{key}\s*=\s*(.+)$", gin, re.MULTILINE)[1])
    with np.load(path, allow_pickle=False) as dataset:
        observation = dataset["obs"][300]
        action = {
            "continuous_action": dataset["continuous_action"][300],
            "discrete_action": dataset["discrete_action"][300],
        }
    return metadata, observation, action


@pytest.mark.parametrize(("scenario", "zones", "ahus", "width"), [
    ("building_train_8/atlanta_1", 30, 3, 71),
    ("building_train_2/atlanta_3", 85, 9, 199),
])
def test_shared_model_zero_init_on_actual_topologies(scenario, zones, ahus, width):
    meta, obs, action = observation_and_action(scenario)
    encoder = EntityEncoder(meta)
    batch = encoder.encode(obs, action)
    assert batch.features["zone"].shape == (zones, 10)
    assert batch.features["ahu"].shape == (ahus, 16)
    model = SharedResidualNetwork()
    result = model.residual(batch)
    assert result.shape == (width,)
    assert not np.any(result)
    assert model.value(batch) == 0


def test_actor_actions_follow_slot_mapping_under_entity_permutation(tmp_path):
    meta, obs, action = observation_and_action("building_train_2/atlanta_3")
    batch = EntityEncoder(meta).encode(obs, action)
    rng = np.random.default_rng(7)
    order = {group: rng.permutation(len(batch.features[group])) for group in GROUPS}
    shuffled = EntityBatch(
        {group: batch.features[group][order[group]] for group in GROUPS},
        {group: batch.slots[group][order[group]] for group in GROUPS},
        batch.width,
    )
    model = SharedResidualNetwork(limit=.1)
    for group in (*GROUPS, "critic"):
        model.parameters[f"{group}_w2"][:] = rng.normal(0, .2, model.parameters[f"{group}_w2"].shape)
    expected = model.residual(batch)
    assert np.any(expected)
    assert np.abs(expected).max() <= .1 + 1e-7
    assert np.isfinite(expected).all()
    np.testing.assert_allclose(model.residual(shuffled), expected, atol=1e-7)
    assert model.value(shuffled) == pytest.approx(model.value(batch), abs=1e-6)
    path = tmp_path / "checkpoint.npz"
    model.save(path)
    checkpoint = SharedResidualNetwork.load(path)
    np.testing.assert_array_equal(checkpoint.residual(batch), expected)
    assert checkpoint.value(batch) == model.value(batch)


def test_observation_index_order_comes_from_metadata():
    meta, obs, action = observation_and_action("building_train_8/atlanta_1")
    expected = EntityEncoder(meta).encode(obs, action)
    permutation = np.random.default_rng(3).permutation(len(obs))
    metadata = {
        **meta,
        "observation_field_names": [meta["observation_field_names"][i] for i in permutation],
        "ahu_zone_assignments": dict(reversed(list(meta["ahu_zone_assignments"].items()))),
    }
    reindexed = EntityEncoder(metadata).encode(obs[permutation], action)
    for group in GROUPS:
        np.testing.assert_array_equal(expected.features[group], reindexed.features[group])
