import pytest

from continue_iteration2_r2 import lock_base
from evaluate_iteration2 import sha256
from run_hybrid import atomic_json
from summarize_iteration2_baselines import BASE, PI


def test_only_matching_manifest_with_passed_gate_can_lock_base(tmp_path):
    report = tmp_path / "comparison.json"
    manifest = tmp_path / "manifest.json"
    output = tmp_path / "locked_base.json"
    source = {"policy": "source-hash"}
    frozen = {"policies": {BASE: {"key": "hybrid"}, PI: {"key": PI}}, "source_sha256": source}
    atomic_json(manifest, frozen)
    result = {
        "group": "D3", "pair_count": 12, "split_sha256": "split-hash",
        "selected_policy": PI, "selected_source_sha256": source,
        "input_sha256": {str(manifest): sha256(manifest)},
        "gates": {PI: {"mean": True, "worst": False}},
    }
    atomic_json(report, result)
    with pytest.raises(ValueError, match="chưa qua"):
        lock_base(report, manifest, output)
    assert not output.exists()
    result["gates"][PI]["worst"] = True
    atomic_json(report, result)
    assert lock_base(report, manifest, output) == PI
    assert lock_base(report, manifest, output) == PI
    atomic_json(manifest, {**frozen, "task": "changed"})
    with pytest.raises(ValueError, match="manifest hiện tại"):
        lock_base(report, manifest, output)
