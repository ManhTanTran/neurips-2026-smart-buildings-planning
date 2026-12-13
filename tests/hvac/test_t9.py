"""Kiểm thử bằng dữ liệu giả, không gọi simulator."""
import json

import numpy as np
import pytest

from research.energy import t9, t9_session


def observation(hour=19, day=6, rooms=(296.5, 296.5), outside=288, count=0):
    names = ["VAV_1_zone_air_temperature_sensor", "VAV_2_zone_air_temperature_sensor",
             "ahs_1_outside_air_temperature_sensor", "num_occupants", "comfort_mode_now",
             "hod_sin_000", "hod_cos_000", "dow_sin_000", "dow_cos_000"]
    meta = dict(n_continuous_action=7, n_discrete_action=2, observation_field_names=names,
                zone_action_indices={f"VAV_{i+1}": dict(supply_air_damper_percentage_command=3+i,
                    reheat_valve_percentage_command=5+i) for i in range(2)},
                ahu_zone_assignments={"1": ["room_1", "room_2"]}, temp_indices=[0], pressure_indices=[1],
                recirculation_indices=[2], water_indices=[], comfort_temp_window=[293, 297])
    h, d = hour*np.pi/12, day*np.pi*2/7
    obs = np.array([*rooms, outside, count, 0, np.sin(h), np.cos(h), np.sin(d), np.cos(d)], dtype=np.float32)
    return meta, obs


def test_m0_bytes():
    meta, _ = observation()
    base, variant = t9.V6Policy(meta), t9.V22Policy(meta)
    for step in range(576):
        _, obs = observation(hour=(6+step/12)%24, day=(6+(72+step)//288)%7,
                             outside=289+4*np.cos(step/40))
        assert t9.command_bytes(base.get_action(obs)) == t9.command_bytes(variant.get_action(obs))
    assert not variant.stats.get("guarded_steps")


@pytest.mark.parametrize("level,params,flush,blocked", [
    (1, {}, True, False), (1, {"hour": 18+55/60}, False, False),
    (2, {"rooms": (295.5, 296)}, True, False), (2, {"rooms": (294.9, 297)}, False, True),
    (3, {"rooms": (295, 295), "outside": 293.5}, False, False),
    (3, {"rooms": (295, 295), "outside": 293.5, "day": 0, "hour": 3}, True, False),
    (5, {"day": 0, "hour": 5}, False, False), (4, {"day": 0, "hour": 4.5}, True, False),
    (2, {"day": 4}, False, False), (1, {"count": 1}, False, False),
])
def test_gate(level, params, flush, blocked):
    meta, obs = observation(**params)
    policy = t9.V22Policy(meta)
    policy.level = level
    policy.get_action(obs)
    assert not policy.stats.get("guarded_steps")
    assert bool(policy.flush_plans) == flush
    assert policy.cold_block == blocked


def test_export(tmp_path, monkeypatch):
    window = t9.Window()
    for i in range(420):
        window.add(([float(i)]*len(t9.FIELDS), b"a", b"b"))
    arm = window.finish()
    assert arm["labels"]["score_288"] == sum(range(288))
    assert arm["labels"]["score_132"] == sum(range(288, 420))
    assert arm["labels"]["reheat_04_09_kwh"] == sum(range(108, 168))
    run = tmp_path/"run"
    monkeypatch.setattr(t9_session, "RUN", run)
    case = t9.CASES[0]
    t9.save(run/case/"night_156.json", dict(case=case, features={"history_hours": 13}, arms={
        str(level): arm for level in range(6)}))
    assert t9_session.export(tmp_path) == 6
    with np.load(tmp_path/"t9_k1_traces.npz") as traces:
        assert traces["hourly"].shape == (6, 35, len(t9.FIELDS))
    t9_session.checkpoint(run, tmp_path, "abc")
    restored = tmp_path/"restored"
    t9_session.restore(tmp_path/"t9_k1_checkpoint.zip", restored, "abc")
    assert json.loads((restored/case/"night_156.json").read_text())["arms"]["0"] == arm

def test_resume_overlapping_nights(tmp_path, monkeypatch):
    from copy import deepcopy

    class FakeTrajectory:
        def __init__(self, case):
            self.i = 0
            self.level = 0

        def features(self):
            return {"history_hours": self.i / 12}

        def step(self):
            self.i += 1
            return [float(self.i + self.level)] * len(t9.FIELDS), bytes([self.level]), b"x"

    calls = []
    def branch(parent, level, path):
        calls.append((parent.i, level))
        child = deepcopy(parent)
        window = t9.Window()
        for step in range(420):
            child.level = level if step < 132 else 0
            window.add(child.step())
        return window.finish()

    case = t9.CASES[0]
    monkeypatch.setattr(t9, "Trajectory", FakeTrajectory)
    monkeypatch.setattr(t9, "fork_window", branch)
    monkeypatch.setattr(t9, "RUN", tmp_path)
    t9.run_case(case, check=True)
    assert calls == [(156, 0)]
    calls.clear()
    t9.run_case(case)
    assert calls == [(start, level) for start in t9.STARTS for level in range(1, 6)]
    for start in t9.STARTS:
        night = json.loads((tmp_path/case/f"night_{start}.json").read_text())
        assert night["arms"]["5"]["labels"]["score_288"] - night["arms"]["0"]["labels"]["score_288"] == 5*132
    calls.clear()
    t9.run_case(case)
    assert not calls
