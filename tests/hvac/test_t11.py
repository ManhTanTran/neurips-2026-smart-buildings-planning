"""Kiểm thử bằng dữ liệu giả, không gọi simulator."""
from copy import deepcopy
from types import SimpleNamespace
import csv

import numpy as np
import pytest

from research.t11_lookahead import t11, t11_session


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
    obs = np.array([*rooms, outside, count, int(6 <= hour < 19 and day < 5), np.sin(h), np.cos(h), np.sin(d), np.cos(d)], dtype=np.float32)
    return meta, obs


def test_p0_bytes():
    meta, _ = observation()
    base, variant = t11.V6Policy(meta), t11.T11Policy(meta)
    for step in range(576):
        _, obs = observation(hour=(6+step/12)%24, day=(6+(72+step)//288)%7,
                             count=step%4, rooms=(292+step%7, 298), outside=289+4*np.cos(step/40))
        assert t11.command_bytes(base.get_action(obs)) == t11.command_bytes(variant.get_action(obs))
    assert not variant.stats.get("guarded_steps")



@pytest.mark.parametrize("arm,dl,dh", [
    ("C05-1", 0, -.5), ("C05-3", 0, -.5), ("C10-1", 0, -1), ("C10-3", 0, -1),
    ("H05-1", .5, 0), ("H05-3", .5, 0), ("H10-1", 1, 0), ("R03-1", -.3, .3),
    ("Z", 0, -.02)])
def test_deadline_and_reset(arm, dl, dh):
    meta, obs = observation(8, 0, count=2)
    p = t11.T11Policy(meta)
    n = 36 if arm.endswith("-3") else 12
    p.intervene(arm, n)
    for i in range(n+1):
        base = deepcopy(p)
        base.intervene("P0", i)
        p.get_action(obs)
        base.get_action(obs)
        for j, delta in enumerate((dl, dh), 1):
            np.testing.assert_allclose(p.debug[j]-base.debug[j], delta if i < n else 0, atol=1e-10)
    assert not p.stats.get("guarded_steps")
    p.intervene(arm, 99)
    p.noise_until = 99
    p.reset()
    assert (p.arm, p.until, p.noise_until) == ("P0", 0, 0)
    _, empty = observation(8, 0)
    p.intervene(arm, 12)
    assert t11.command_bytes(p.get_action(empty)) == t11.command_bytes(t11.V6Policy(meta).get_action(empty))


@pytest.mark.parametrize("arm", ["S-60", "S-30", "S+30", "S+60"])
def test_shift(arm):
    meta, obs = observation(2, 0)
    p = t11.T11Policy(meta)
    p.intervene(arm, 48)
    p.seen = np.array([285., 285.])
    p.lead_scale = 1.3
    gap = 293 + p.BASE_MARGIN + p.MARGIN_SIGMA*p.noise[0] - 285
    lead = (p.LEAD_BASE_HOURS+p.LEAD_HOURS_PER_K*gap)*1.3 - int(arm[1:])/60
    for diff in (.001, -.001):
        assert p._targets(obs, p.seen, 6-lead-diff, 0)[3] == (diff < 0)
    assert p.lead_scale == 1.3 and p.WINDOW_HOURS == 3.5
    assert p.LEAD_MAX_HOURS == t11.V6Policy.LEAD_MAX_HOURS
    if arm == "S+60":
        assert p._shifted_lead(np.full(2, 295.)) == 0.


@pytest.mark.parametrize("arm", ["C05-3", "C10-3", "H05-3"])
def test_16_continuation(arm):
    meta, _ = observation()
    sim = SimpleNamespace(policy=t11.T11Policy(meta))
    sim.policy.k = 384
    t11.apply(sim, 384, arm)
    def step(s):
        k = s.policy.k
        _, obs = observation((6+k/12)%24, (k-216)//288, rooms=(292, 298), count=2)
        raw = t11.command_bytes(s.policy.get_action(obs))
        assert not s.policy.stats.get("guarded_steps")
        return raw
    for _ in range(24):
        step(sim)
    old, z, cancel = deepcopy(sim), deepcopy(sim), deepcopy(sim)
    t11.apply(sim, 408, "P0")
    t11.apply(z, 408, "Z")
    t11.apply(cancel, 408, "V6")
    assert cancel.policy.arm == "P0"
    for i in range(408, t11.bounds(384)[0]):
        assert step(sim) == step(old)
        if i == 408:
            step(z)
            np.testing.assert_allclose(z.policy.debug[1], sim.policy.debug[1])
            np.testing.assert_allclose(z.policy.debug[2], sim.policy.debug[2]-.02)
    assert "V6" not in t11.options(16) and "V6" in t11.options(16, arm)


class Fake:
    def __init__(self, case, **kwargs):
        self.policy = t11.T11Policy(observation()[0])

    def step(self):
        p = self.policy
        name = p.arm if p.k < p.until else "P0"
        p.k += 1
        score = .5 if name == "C10-3" else 1.
        return [score]*10, name.encode(), b"x"

    def features(self):
        return {"hour": t11.POINTS[self.policy.k][1]}


def test_resume_timeout(tmp_path, monkeypatch, capsys):
    session = t11_session
    case = t11.CASES[0]
    run = tmp_path/"run"
    def point(folder):
        for m in (session, t11):
            monkeypatch.setattr(m, "RUN", folder)
    point(run)
    monkeypatch.setattr(t11, "Trajectory", Fake)
    calls = []
    def branch(parent, start, arm, path):
        calls.append(start)
        child = deepcopy(parent)
        t11.apply(child, start, arm)
        return t11.collect(child, start, *t11.bounds(start))
    monkeypatch.setattr(t11, "fork_window", branch)
    t11.check_fork(case)
    t11.baseline(case)
    t11.run_case(case)
    expected = {p.name: t11.read(p)["chosen"] for p in (run/case).glob("point*.json")}
    assert len(expected) == 20 and expected["point_0384.json"] == "C10-3"
    done = t11.read(run/case/"done.json")
    assert done["baseline"]["total_score"] == 1728
    assert done["oracle"]["total_score"] == 1728-4*3*36*.5
    assert session.export(tmp_path) == (176, 1)
    with (tmp_path/"t11_decisions.csv").open(encoding="utf-8-sig") as f:
        assert sum(r["lenh_dang_chay"] != "" for r in csv.DictReader(f)) == 32
    partial = tmp_path/"partial"
    point(partial)
    for name in ("baseline.json", *sorted(expected)[:4]):
        t11.save(partial/case/name, t11.read(run/case/name))
    monkeypatch.setattr(session, "worker_limit", lambda: 2)
    session.run(tmp_path, "abc", 0)
    assert "cần chạy tiếp" in t11.read(tmp_path/"t11_result.json")["status"]
    assert "phiên 8 giờ" in capsys.readouterr().out
    restored = tmp_path/"restored"
    session.restore(tmp_path/"t11_checkpoint.zip", restored, "abc")
    point(restored)
    calls.clear()
    t11.run_case(case)
    assert min(calls) == 408
    assert expected == {p.name: t11.read(p)["chosen"] for p in (restored/case).glob("point*.json")}
    assert done == t11.read(restored/case/"done.json")
    bad = restored/case/"point_0240.json"
    receipt = t11.read(bad)
    receipt["arms"][receipt["chosen"]]["prefix_sha"] = "sai"
    t11.save(bad, receipt)
    with pytest.raises(ValueError, match="SHA-256"):
        t11.run_case(case)


def test_child_error(tmp_path, monkeypatch):
    def stop(code):
        raise SystemExit(code)
    monkeypatch.setattr(t11.os, "_exit", stop)
    path = tmp_path/"240_Z.json"
    sim = Fake("")
    def fail():
        raise ValueError("lỗi mô phỏng giả")
    sim.step = fail
    with pytest.raises(SystemExit) as err:
        t11.child_window(sim, 240, "Z", path, lambda: None)
    with pytest.raises(RuntimeError, match="240_Z.*lỗi mô phỏng giả"):
        t11.read_child(path, err.value.code)


def test_filter():
    def arm(score, action):
        return dict(labels=dict(score=score), action_sha=action, occupancy_sha="a")
    arms = dict(P0=arm(1000, "a"), Z=arm(999, "b"), V6=arm(999, "c"), other=arm(980, "a"))
    assert t11.choose(arms) == "P0"
    arms["V6"] = arm(998, "c")
    assert t11.choose(arms) == "V6"
    arms["Z"] = arm(997, "d")
    assert t11.choose(arms) == "P0"
    arms["Z"]["occupancy_sha"] = "b"
    with pytest.raises(ValueError, match="occupancy_sha"):
        t11.choose(arms)

def test_morning_noise_and_minimum_band():
    meta, obs = observation(5.75, 0, rooms=(292., 298.))
    p = t11.T11Policy(meta)
    p.intervene("Z", 3)
    base = t11.V6Policy(meta)
    for hour in (2, 5.75):
        p.seen = base.seen = obs[:2]
        low, high, _, engaged = p._targets(obs, p.seen, hour, 0)
        ref_low, ref_high, _, _ = base._targets(obs, p.seen, hour, 0)
        assert engaged == (hour == 5.75)
        np.testing.assert_allclose(low-ref_low, .02 if engaged else 0, atol=1e-10)
        np.testing.assert_array_equal(high, ref_high)
    meta, obs = observation(16, 0, count=1)
    meta["comfort_temp_window"] = [293., 294.]
    for arm in ("C10-3", "H10-1"):
        p = t11.T11Policy(meta)
        p.intervene(arm, 12)
        p.noise_until = 12
        p.get_action(obs)
        low, high = p.debug[1:3]
        assert np.all(low <= high-.2)
        np.testing.assert_allclose(high-low, .2)


def test_schedule():
    assert len(t11.CASES) == 12 and len(t11.POINTS) == 20
    assert list(t11.POINTS)[:5] == [240, 312, 348, 384, 408]
    assert [t11.bounds(k)[0]-k for k in list(t11.POINTS)[:5]] == [372, 300, 264, 228, 204]
    assert t11.bounds(max(t11.POINTS))[0] == 1476
