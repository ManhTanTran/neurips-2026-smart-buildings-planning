"""Kiểm tra schema, fold và deterministic search của Phase 5."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research/controllers"))

import tune_controller as tuning  # noqa: E402


def test_frozen_folds_cover_each_public_episode_once_per_axis():
    protocol, folds, _ = tuning.load_inputs()
    assert folds["scenario_count"] == 30
    assert len(folds["leave_one_building_out"]) == 6
    assert len(folds["leave_one_weather_station_out"]) == 5
    for axis in ("leave_one_building_out", "leave_one_weather_station_out"):
        flattened = [key for fold in folds[axis] for key in fold["scenario_keys"]]
        assert sorted(flattened) == sorted(folds["scenario_keys"])
        assert len(flattened) == len(set(flattened))
    assert protocol["final_transfer_check"]["use_in_search"] is False


def test_seeded_search_is_repeatable_and_changes_one_field_per_trial():
    protocol, _, _ = tuning.load_inputs()
    first = tuning.generate_trials(protocol)
    second = tuning.generate_trials(protocol)
    assert first == second
    assert len(first) == protocol["search"]["candidate_count"] == 9
    base = protocol["base_config"]
    for trial in first:
        changed = [key for key in base if trial["config"][key] != base[key]]
        assert changed == [trial["changed_field"]]


def test_score_matches_equal_weight_episode_metric():
    assert tuning.scenario_score("case", -1080.0, 8640) == 0.125
    assert tuning.scenario_score("case", 1080.0, 8640) == 0.125


def test_grouped_scores_preserve_building_and_weather_axes():
    rows = [
        {"scenario": "building_train_1/fairbanks_1", "score": 0.2},
        {"scenario": "building_train_1/phoenix_5", "score": 0.1},
        {"scenario": "building_train_2/fairbanks_2", "score": 0.4},
    ]
    by_building = tuning._group_scores(rows, "building")
    assert abs(by_building["building_train_1"] - 0.15) < 1e-12
    assert by_building["building_train_2"] == 0.4
    by_weather = tuning._group_scores(rows, "weather_station")
    assert abs(by_weather["fairbanks"] - 0.3) < 1e-12
    assert by_weather["phoenix"] == 0.1
