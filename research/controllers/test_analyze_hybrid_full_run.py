import json
from pathlib import Path

import pytest

from research.controllers.analyze_hybrid_full_run import (
    build_rows,
    grouped_means,
    successful_episode_runtimes,
    weather_station,
)


def test_build_rows_uses_manifest_scenarios_and_baseline_metric(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    manifest = {
        "dataset": {"scenario_keys": ["building_train_1/atlanta_2"]},
        "simulation": {"steps_per_scenario": 2},
        "policy": {"key": "hybrid"},
        "comparison": {"baseline_policies": ["pid", "pid_water"]},
    }
    summary = run_dir / "building_train_1/atlanta_2/hybrid/summary.json"
    summary.parent.mkdir(parents=True)
    summary.write_text(
        json.dumps({"policy": "hybrid", "total_steps": 2, "total_reward": -2.0}),
        encoding="utf-8",
    )

    rows = build_rows(
        run_dir,
        manifest,
        {"building_train_1/atlanta_2": {"pid": -4.0, "pid_water": -1.0}},
    )

    assert len(rows) == 1
    assert rows[0]["score"] == 1.0
    assert rows[0]["pid_score"] == 2.0
    assert rows[0]["pid_water_score"] == 0.5
    assert rows[0]["best_reference"] == "pid_water"
    assert rows[0]["weather_station"] == "atlanta"


def test_build_rows_rejects_missing_manifest_scenario(tmp_path: Path) -> None:
    manifest = {
        "dataset": {"scenario_keys": ["building_train_1/atlanta_2"]},
        "simulation": {"steps_per_scenario": 8640},
        "policy": {"key": "hybrid"},
        "comparison": {"baseline_policies": ["pid"]},
    }

    with pytest.raises(ValueError, match="missing policy summary"):
        build_rows(tmp_path, manifest, {"building_train_1/atlanta_2": {"pid": -1.0}})


def test_grouped_means_preserves_equal_scenario_weighting() -> None:
    rows = [
        {"building": "b1", "score": 1.0, "pid_score": 3.0},
        {"building": "b1", "score": 3.0, "pid_score": 1.0},
        {"building": "b2", "score": 7.0, "pid_score": 9.0},
    ]

    result = grouped_means(rows, "building", ["pid"])

    assert result == [
        {"group": "b1", "scenario_count": 2, "hybrid_score": 2.0, "pid_score": 2.0},
        {"group": "b2", "scenario_count": 1, "hybrid_score": 7.0, "pid_score": 9.0},
    ]


def test_weather_station_drops_only_trailing_numeric_strip_id() -> None:
    assert weather_station("fairbanks_12") == "fairbanks"
    assert weather_station("custom_climate") == "custom_climate"


def test_successful_episode_runtimes_requires_manifest_coverage(tmp_path: Path) -> None:
    execution = tmp_path / "execution"
    execution.mkdir()
    (execution / "events.jsonl").write_text(
        json.dumps(
            {
                "event": "completed_and_promoted",
                "scenario": "building_train_1/atlanta_2",
                "wall_seconds": 12.5,
                "steps": 8640,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    assert successful_episode_runtimes(tmp_path, ["building_train_1/atlanta_2"]) == [12.5]
    with pytest.raises(ValueError, match="successful event keys differ"):
        successful_episode_runtimes(
            tmp_path,
            ["building_train_1/atlanta_2", "building_train_2/denver_8"],
        )
