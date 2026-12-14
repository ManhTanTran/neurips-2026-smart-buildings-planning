import pytest
import yaml

from summarize_iteration2_baselines import BASE, OFF, PI, PID, SPLIT, decide, historical_d0, metrics, paired


def test_public_history_reproduces_reported_means():
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
    pairs = split["historical_pairs"]["D0"]
    scores, sources, evidence = historical_d0(pairs)
    assert len(pairs) == 30 and len(sources) == 33
    assert evidence[BASE]["mean_components_per_step"]["total_normalized_energy_cost"] == pytest.approx(.05478429)
    assert evidence[PID]["mean_components_per_step"]["total_normalized_carbon_emission"] == pytest.approx(.05006071)
    assert f"{metrics(scores[PID])['mean']:.5f}" == "0.05787"
    assert f"{metrics(scores[BASE])['mean']:.5f}" == "0.04311"
    assert len(paired(scores[PID], scores[BASE])["deltas"]) == 30
    with pytest.raises(ValueError, match="Thiếu cặp"):
        paired({"a": .1}, {"b": .1})


def test_score_tail_and_startup_gates_can_reject_lowest_mean():
    protocol = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))["protocol"]
    pairs = [f"building_{i}/weather_1" for i in range(10)]
    scores = {
        BASE: dict.fromkeys(pairs, .5),
        PID: {**dict.fromkeys(pairs, .25), pairs[-1]: .6},
        PI: dict.fromkeys(pairs, .46),
        OFF: dict.fromkeys(pairs, .41),
    }
    startup = {PI: dict.fromkeys(pairs, .1), OFF: dict.fromkeys(pairs, .12)}
    _, gates, selected = decide(scores, protocol, startup)
    assert gates[PID]["mean"] and not gates[PID]["worst"]
    assert gates[OFF]["mean"] and not gates[OFF]["startup_p90_vs_pi"]
    assert selected == PI
    scores[PI] = dict.fromkeys(pairs, .49)
    assert decide(scores, protocol, startup)[-1] == BASE
