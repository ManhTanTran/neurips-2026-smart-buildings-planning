import pytest

import continue_iteration2_residual as continuation
from continue_iteration2_residual import select_zero_cases
from run_hybrid import atomic_json


def test_selects_warm_small_and_cold_large_with_reproducible_ties():
    temperatures = {"warm": 28.0, "cold": 4.0}
    candidates = [
        {"scenario": f"building_{building}/{strip}", "zones": zones, "ahus": ahus}
        for building, zones, ahus in [(1, 30, 3), (2, 85, 9), (3, 30, 3)]
        for strip in temperatures
    ]
    assert [row["scenario"] for row in select_zero_cases(reversed(candidates), temperatures)] == [
        "building_1/warm", "building_2/cold",
    ]
    with pytest.raises(ValueError, match="hai topology"):
        select_zero_cases(candidates[:2], temperatures)


@pytest.mark.parametrize("stop_at", ("zero_residual", "D3", "D4"))
def test_pilot_respects_terminal_gates(stop_at, tmp_path, monkeypatch):
    zero = tmp_path / "zero.json"
    atomic_json(zero, {"status": "STOP" if stop_at == "zero_residual" else "PASS",
                       "gate": {"group": "zero_residual", "status": "STOP"}})
    calls = []
    monkeypatch.setattr(continuation.subprocess, "run", lambda *args, **kwargs: calls.append("tests"))
    monkeypatch.setattr(continuation, "command", lambda script, *args: calls.append(script))

    def evaluate(group, lock, training, prior=None):
        calls.append(group)
        assert (prior is None) == (group == "D3")
        return tmp_path / "pilot.json", {"gate": {"group": group, "status": "STOP" if group == stop_at else "PASS"}}

    monkeypatch.setattr(continuation, "evaluate_pilot", evaluate)
    monkeypatch.setattr(continuation, "record_final_gate", lambda result: calls.append(result["gate"]["status"]))
    continuation.run_pilot(tmp_path / "lock.json", zero)
    expected = [] if stop_at == "zero_residual" else ["tests", "train_residual_ppo.py", "D3"]
    if stop_at == "D4":
        expected.append("D4")
    assert calls == [*expected, "STOP"]
