"""Kiểm thử bằng dữ liệu giả, không gọi simulator."""
import json

import numpy as np
import pytest

from hvac.policies.v22_night_planner.policy import V22Policy
from research.energy import t13, t13_session
from research.energy.t13_policy import T13Policy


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



def check_action(action):
    c, d = action["continuous_action"], action["discrete_action"]
    assert c.shape == (7,) and c.dtype == np.float32 and (abs(c) <= 1).all()
    assert d.shape == (2,) and d.dtype == np.int32 and np.isin(d, [0,1]).all()


@pytest.mark.parametrize("branch", ["N0", "N1"])
def test_bytes(branch):
    meta, _ = observation()
    base = t13.V6Policy(meta) if branch == "N0" else V22Policy(meta)
    p = T13Policy(meta)
    p.branch = branch
    base.level = 3
    for i in range(2016):
        hour = (6+i/12)%24
        _, obs = observation(hour, (6+(72+i)//288)%7, (296+np.sin(i/30), 298), 290+6*np.cos(i/50))
        obs[4] = 6 <= hour < 19
        a = p.get_action(obs)
        check_action(a)
        assert t13.command_bytes(a) == t13.command_bytes(base.get_action(obs))
    assert not p.stats.get("guarded_steps") and not base.stats.get("guarded_steps")


@pytest.mark.parametrize("branch", ["N2", "N3", "N4", "N5"])
def test_select_reset(branch):
    meta, obs = observation(rooms=(298, 290), outside=286)
    p = T13Policy(meta)
    p.branch = branch
    if branch == "N5":
        p.set_oracle([10, 0])
    else:
        class Forbidden:
            def __array__(self, *args, **kwargs):
                raise AssertionError("Đã đọc dữ liệu tương lai")
        with pytest.raises(PermissionError):
            p.set_oracle(Forbidden())
        p.forecast[0] = 10
    a = p.get_action(obs)
    check_action(a)
    assert not p.stats.get("guarded_steps")
    assert list(p.selected) == [1, 0]
    assert a["continuous_action"][4] == pytest.approx(-.8)
    assert 0 < p.remaining[0] < 10
    assert p.stored[0] > 0
    assert p._step_model(p.seen, p.applied[-1], p.load)[0] >= (293 if branch == "N5" else 294.25)-1e-8
    p.reset()
    assert not any(x.any() for x in (p.stored, p.selected, p.today, p.remaining, p.forecast))
    assert not p._oracle_ready and p.branch == "N0"


@pytest.mark.parametrize("kwargs", [{}, {"day":4}, {"count":2}, {"outside":np.nan}])
def test_fallback(kwargs):
    meta, obs = observation(**kwargs)
    p = T13Policy(meta)
    p.branch = "N3"
    if kwargs:
        p.forecast[:] = 10
    assert t13.command_bytes(p.get_action(obs)) == t13.command_bytes(t13.V6Policy(meta).get_action(obs))
    assert p.fallbacks == int("outside" in kwargs)
    assert not p.selected.any()


def test_chiller_only():
    for outside in (285, 305):
        meta, obs = observation(12, 0, (301,302), outside, 4)
        obs[4] = 1
        p = T13Policy(meta)
        p.get_action(obs)
        assert p.applied[-1][0].sum() > 0
        p.get_action(observation(19, 0)[1])
        assert (p.forecast.sum() > 0) == (outside == 305)


def test_export(tmp_path, monkeypatch):
    w = t13.Window()
    for i in range(420):
        w.add(([i]*7, b"a", b"b", np.array([300.-i]), np.ones(1)))
    arm = dict(**w.finish(), forecast_kwh=[2], stored_kwh=[3], selected=[5], fallbacks=0)
    assert arm["labels"]["score_288"] == sum(range(288))
    assert arm["labels"]["score_132"] == sum(range(288,420))
    assert arm["actual_kwh"] == [156] and arm["min_k"] == [169]
    run = tmp_path/"run"
    case = t13.CASES[0]
    monkeypatch.setattr(t13_session, "RUN", run)
    ref = {"scores": {case: {"156": {"0":sum(range(288)), "1":sum(range(288))}}}}
    monkeypatch.setattr(t13, "reference", lambda:ref)
    t13.save(run/case/"night_156.json", dict(zones=["VAV_1"], arms={k:arm for k in "012345"}))
    assert t13_session.export(tmp_path) == 6
    with np.load(tmp_path/"t13_rooms.npz") as data:
        assert data["rooms"]["truth_n0_kwh"].tolist() == [156]*6
    t13_session.checkpoint(run,tmp_path,"abc")
    t13_session.restore(tmp_path/"t13_k1_checkpoint.zip",tmp_path/"copy","abc")
    assert json.loads((tmp_path/"copy"/case/"night_156.json").read_text())["arms"]["0"] == arm
    ref["scores"][case]["156"]["1"] += 1
    with pytest.raises(ValueError, match="Dừng nối"):
        t13_session.export(tmp_path)



def test_reheat_cost_blocks_unprofitable_flush():
    meta, obs = observation(rooms=(298, 294), outside=286)
    p = T13Policy(meta)
    p.branch = "N2"
    p.forecast[0] = 10
    assert t13.command_bytes(p.get_action(obs)) == t13.command_bytes(t13.V6Policy(meta).get_action(obs))
    assert p.remaining[0] == 10


def test_daytime_limits():
    meta, obs = observation(10, 0, (296.8,296.8), 288, 2)
    obs[4] = 1
    p = T13Policy(meta)
    p.branch = "N4"
    p.remaining[:] = 10
    p.get_action(obs)
    assert p._period == "ngày"
    group = p.members[0]
    base = dict(run=1, pressure=200, damper=np.full(2,.1), conductance=np.full(2,76.4),
                supply=np.full(2,288.))
    args = (group, p.seen, np.zeros(2), p.seen, 288, np.full(2,2.))
    plan = p._storage(base,*args)
    assert (plan["damper"] > base["damper"]).all()
    assert plan["recirc"] == 0 and (plan["supply"] == 288).all()
    after = p._step_model(p.seen,(plan["conductance"],plan["supply"],plan["coil"],True,p.seen),np.zeros(2))
    assert (after >= 295.2-1e-8).all() and (after <= 297).all()
    base["run"] = 0
    assert p._storage(base,*args) is base


def test_budget_cap_and_airflow():
    meta, obs = observation(rooms=(302,302), outside=291)
    p = T13Policy(meta)
    p.branch = "N3"
    p.forecast[:] = 1e-9
    p.get_action(obs)
    assert not p.selected.any()
    p.remaining[:] = 100
    p.gain[:] = 1e-6
    plan = p._storage({}, p.members[0],p.seen,np.zeros(2),p.seen,291,np.full(2,80.))
    assert plan["conductance"].sum()/p.AIR_WK == pytest.approx(20)
    assert np.all(plan["damper"] >= .1)


def test_overlapping_nights_control_and_resume(tmp_path, monkeypatch):
    from copy import deepcopy
    from types import SimpleNamespace

    class Fake:
        def __init__(self, case, control=False):
            self.i = 0
            self.policy = self
            self.zones = ["VAV_1"]
            self.obs = None
            self.env = SimpleNamespace(building=SimpleNamespace(
                current_timestamp=SimpleNamespace(hour=19,minute=0,dayofweek=6)))
            self.branch = "N0"
            self.forecast = self.stored = self.selected = np.array([0])
            self.fallbacks = 0

        def _clock(self, obs):
            return 19, 6

        def set_oracle(self, truth):
            assert self.branch == "N5" and truth == [156.]

        def step(self):
            self.i += 1
            level = int(self.branch[1])
            return [self.i+level]*7, bytes([level]), b"x", np.array([295.]), np.ones(1)

    calls = []
    def fork(parent, level, path, truth):
        calls.append((parent.i,level))
        assert (truth is None) == (level != 5)
        return t13.evaluate_arm(deepcopy(parent),level,truth)

    case = t13.CASES[0]
    scores = {str(i): {"0":sum(range(i+1,i+289)), "1":sum(range(i+1,i+289))+132} for i in t13.STARTS}
    monkeypatch.setattr(t13,"reference",lambda:{"scores":{case:scores}})
    monkeypatch.setattr(t13,"Trajectory",Fake)
    monkeypatch.setattr(t13,"fork_window",fork)
    monkeypatch.setattr(t13,"RUN",tmp_path)
    t13.run_case(case,check=True)
    calls.clear()
    t13.run_case(case)
    assert calls == [(i,n) for i in t13.STARTS for n in range(6)]
    arms = json.loads((tmp_path/case/"night_156.json").read_text())["arms"]
    for n in range(6):
        delta = arms[str(n)]["labels"]["score_420"] - arms["0"]["labels"]["score_420"]
        assert delta == n*(252 if n == 4 else 132)
    calls.clear()
    t13.run_case(case)
    assert not calls
    t13.control_case(case)
    assert (tmp_path/case/"done.json").is_file()
