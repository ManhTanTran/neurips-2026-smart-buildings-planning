from collections import Counter

import yaml

from audit_rollout_artifacts import ROOT, audit, identify


def test_ignores_scorer_tree_and_other_tuning_trials():
    row = {"source": "P5", "summary_path": "runs/chosen/finalist-score-tree/a/summary.json"}
    assert identify(row, "chosen") is None
    row["summary_path"] = "runs/other/finalist/a/summary.json"
    assert identify(row, "chosen") is None
    row["summary_path"] = "runs/chosen/finalist/a/summary.json"
    assert identify(row, "chosen") == "hybrid_p5_selected"


def test_real_inventory_validates_full_traces_and_m4_scorer():
    path = ROOT / "configs/research_iteration_2/failure-cases-v1.yaml"
    rows = audit(yaml.safe_load(path.read_text(encoding="utf-8")))
    assert len({(row["scenario"], row["policy"]) for row in rows}) == 21
    assert Counter(row["coverage"] for row in rows) == {
        "trace": 15,
        "score_only": 4,
        "missing": 2,
    }
    for row in rows:
        if row["coverage"] == "trace":
            assert row["files"]["timeseries.csv"]["columns"][:3] == ["timestamp", "reward", "occupancy"]
        if row["coverage"] != "missing":
            assert row["score"] > 0
