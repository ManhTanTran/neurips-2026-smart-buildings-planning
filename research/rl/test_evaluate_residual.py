from evaluate_residual import BASE, pilot_gate

PROTOCOL = {
    "primary_min_relative_improvement": .05,
    "p90_max_relative_regression": .05,
    "worst_max_relative_regression": .10,
}


def test_d3_promotion_needs_consistent_directions_and_gates():
    rows = {BASE: {"a": 1, "b": 1}, "seed_11": {"a": .8, "b": .8},
            "seed_23": {"a": .81, "b": .9}, "seed_47": {"a": .85, "b": .95}}
    assert pilot_gate(rows, PROTOCOL, "D3")["selected_seed_policy"] == "seed_11"
    rows["seed_47"]["b"] = 1.2
    assert pilot_gate(rows, PROTOCOL, "D3")["status"] == "STOP"


def test_d4_does_not_switch_away_from_seed_selected_on_d3():
    rows = {BASE: {"a": 1, "b": 1, "c": 1}, "seed_11": {"a": .8, "b": .9, "c": .9},
            "seed_23": {"a": .6, "b": .9, "c": .9}, "seed_47": {"a": .85, "b": .95, "c": .95}}
    assert pilot_gate(rows, PROTOCOL, "D4", "seed_11")["selected_seed_policy"] == "seed_11"
    rows["seed_11"]["c"] = 1.3
    assert pilot_gate(rows, PROTOCOL, "D4", "seed_11")["status"] == "STOP"
