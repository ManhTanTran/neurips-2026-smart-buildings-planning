import pytest

from run_iteration2_final import FINALIST, INCUMBENT, gate_d5, select_finalist

PROTOCOL = {
    "primary_min_relative_improvement": .05,
    "p90_max_relative_regression": .05,
    "worst_max_relative_regression": .10,
}


def test_finalist_selection_only_compares_matched_d4_cases():
    rule = {"family": "hybrid"}
    residual = {"family": "residual"}
    d4 = {"a": 1, "b": 1, "c": 1, "extra": .01}
    assert select_finalist(rule, d4, residual, {"a": .8, "b": .8, "c": .8}, PROTOCOL)[0] == residual
    assert select_finalist(rule, d4, residual, {"a": .6, "b": .6, "c": 1.2}, PROTOCOL)[0] == rule
    with pytest.raises(ValueError, match="cùng subset"):
        select_finalist(rule, d4, residual, {"missing": .1}, PROTOCOL)


def test_d5_mean_gain_does_not_override_failure_in_worst_case():
    pairs = [f"building_{i//5}/weather_{i%5}" for i in range(30)]
    base = dict.fromkeys(pairs, 1.0)
    candidate = dict.fromkeys(pairs, .9)
    assert gate_d5({INCUMBENT: base, FINALIST: candidate}, PROTOCOL)["selected_policy"] == FINALIST
    candidate[pairs[-1]] = 1.12
    result = gate_d5({INCUMBENT: base, FINALIST: candidate}, PROTOCOL)
    assert result["checks"]["mean"] and not result["checks"]["worst"]
    assert result["selected_policy"] == INCUMBENT
    assert gate_d5({INCUMBENT: base}, PROTOCOL)["status"] == "NO_FINALIST"
