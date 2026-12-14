import csv
import json
import re
import subprocess
import sys

import pytest

from evaluate_iteration2 import ROOT, STARTER, aggregate, artifact_hashes, build_manifest, reusable


def test_short_runs_cannot_enter_scored_manifest():
    with pytest.raises(ValueError, match="8.640"):
        build_manifest("short", "R2.2", "scored", 12, ["pid_water"], ["building_0500/minneapolis_1"], STARTER)


def test_official_scorer_parity_on_30_historical_pid_pairs(tmp_path):
    path = ROOT / "reports/baselines/baseline-reference-30x8640-v1-summary/episode_results.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["policy"] == "pid_water"]
    assert len(rows) == 30
    records = []
    for row in rows:
        scenario = row["scenario_key"]
        out = tmp_path / scenario / "pid_water"
        out.mkdir(parents=True)
        reward = float(row["total_reward"])
        (out / "summary.json").write_text(
            json.dumps({"total_steps": int(row["total_steps"]), "total_reward": reward}),
            encoding="utf-8",
        )
        records.append({
            "policy_id": "pid_water", "scenario": scenario,
            "status": "validated", "total_reward": reward,
        })
    manifest = {
        "policies": {"pid_water": {}}, "scenarios": [r["scenario"] for r in records], "kind": "scored"
    }
    expected = aggregate(manifest, records)["metrics"]["pid_water"]["mean"]
    output = subprocess.check_output(
        [sys.executable, str(STARTER / "score_leaderboard.py"), str(tmp_path),
         "--policy", "pid_water", "--expect", "30"],
        cwd=STARTER, text=True,
    )
    assert re.search(rf"LEADERBOARD SCORE = {expected:.5f}\s+over 30 scenarios", output)
    assert f"{expected:.5f}" == "0.05787"
    with pytest.raises(ValueError, match="Thiếu lượt"):
        aggregate(manifest, records[:-1])


def test_resume_revalidates_artifact_hash_and_manifest(tmp_path):
    path = tmp_path / "episode"
    path.mkdir()
    (path / "summary.json").write_text('{"policy":"pid_water","total_steps":1,"total_reward":-1}', encoding="utf-8")
    (path / "timeseries.csv").write_text("reward\n-1\n", encoding="utf-8")
    for name in ("reward_components.csv", "ahu_log.csv"):
        (path / name).write_text("timestamp\n2026-01-01\n", encoding="utf-8")
    record = {
        "status": "validated", "manifest_sha256": "manifest-1", "policy_id": "pid_water",
        "scenario": "building_0500/minneapolis_1", "output_dir": "episode",
        "artifact_sha256": artifact_hashes(path),
    }
    args = ("pid_water", record["scenario"], "pid_water", 1)
    assert reusable(record, tmp_path, "manifest-1", *args)
    assert not reusable(record, tmp_path, "other-manifest", *args)
    (path / "ahu_log.csv").write_text("timestamp\n2026-01-02\n", encoding="utf-8")
    assert not reusable(record, tmp_path, "manifest-1", *args)
