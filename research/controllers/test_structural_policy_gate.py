import pytest

from structural_policy_gate import choose_finalists, compare, pick_incumbent

PROTOCOL = {
    "primary_min_relative_improvement": .05,
    "p90_max_relative_regression": .05,
    "worst_max_relative_regression": .10,
}
PAIRS = [f"building_{i}/weather_1" for i in range(8)]


def scores(value):
    return dict.fromkeys(PAIRS, value)


def test_selects_only_two_and_rejects_improvement_without_ablation_gain():
    candidates = {"p": scores(.90), "pi": scores(.89), "max": scores(.75), "p90": scores(.80)}
    selectors = dict.fromkeys(candidates, "incumbent")
    selectors["pi"] = "p"
    result = choose_finalists(scores(1), candidates, selectors, PROTOCOL)
    assert result["finalists"] == ["max", "p90"]
    assert result["comparisons"]["pi"]["incumbent"]["pass"]
    assert not result["comparisons"]["pi"]["ablation"]["pass"]


def test_finalist_needs_direction_on_d4_and_p90_worst_gates():
    reference = scores(1)
    d3 = {"p": compare(scores(.85), reference, PROTOCOL, group="D3")}
    assert d3["p"]["pass"]
    d4 = {"p": compare(scores(.98), reference, PROTOCOL, group="D4")}
    assert pick_incumbent("base", ["p"], d3, d4) == "p"
    bad_tail = scores(.85)
    bad_tail[PAIRS[-1]] = 1.2
    d4["p"] = compare(bad_tail, reference, PROTOCOL, group="D4")
    assert d4["p"]["gates"]["mean"] and not d4["p"]["gates"]["worst"]
    assert pick_incumbent("base", ["p"], d3, d4) == "base"
    with pytest.raises(ValueError, match="đúng đánh giá"):
        pick_incumbent("base", ["p"], d3, {})
    with pytest.raises(ValueError, match="Thiếu cặp"):
        compare({PAIRS[0]: .85}, reference, PROTOCOL, group="D4")


def test_fixed_p5_mean_reference_does_not_compete_for_a_finalist_slot():
    result = choose_finalists(
        scores(.9), {"tail_max": scores(.8)}, {"tail_max": "p5_mean"}, PROTOCOL,
        reference_scores={"p5_mean": scores(.82)},
    )
    assert not result["finalists"]
    assert result["comparisons"]["tail_max"]["incumbent"]["pass"]
    assert not result["comparisons"]["tail_max"]["ablation"]["pass"]
