"""Chỉ kiểm tra trên dữ liệu giả, không khởi tạo môi trường."""
from types import SimpleNamespace
import json
import numpy as np
import pytest

from hvac.registry import policy_type
from research.energy.v23c_rls import benchmark as bench
from research.energy.v23c_rls.policy import Experiment, ZoneRLS, PARAMS, verify
from research.energy.v23c_rls.rollout import validate
from research.energy.v23c_rls.metrics import paired


def meta(n):
    zones = [f"VAV_{i+1}" for i in range(n)]
    return dict(n_continuous_action=5+2*n, n_discrete_action=2,
                observation_field_names=[z+"_zone_air_temperature_sensor" for z in zones]+[
                    "ahs_AHU_1_outside_air_temperature_sensor", "hws_supply_water_temperature_sensor",
                    "comfort_mode_now", "num_occupants"],
                zone_action_indices={z: dict(supply_air_damper_percentage_command=3+i,
                                             reheat_valve_percentage_command=3+n+i)
                                     for i, z in enumerate(zones)},
                ahu_zone_assignments={"AHU_1": [f"room_{i+1}" for i in range(n)]},
                temp_indices=[0], pressure_indices=[1, 4+2*n], recirculation_indices=[2],
                water_indices=[3+2*n], comfort_temp_window=(292., 298.))


@pytest.mark.parametrize("n", [1, 4, 31])
def test_parity_reset_missing(n):
    p = Experiment(meta(n))
    base = type("Control", (policy_type("v20"),), PARAMS)(meta(n))
    verify(p)
    for i in range(80):
        obs = np.r_[np.full(n, 299.+np.sin(i*.3)), 305.+np.cos(i), 333., 1., 2.]
        if i in (20, 21):
            obs[0] = np.nan
        if i == 40:
            obs[n] = np.nan
        a, b = p.get_action(obs), base.get_action(obs)
        validate(a, {"continuous_action": SimpleNamespace(shape=(5+2*n,)),
                     "discrete_action": SimpleNamespace(shape=(2,))})
        assert all(a[key].tobytes() == b[key].tobytes() for key in b)
        if i == 19:
            frozen = p.model.count[0]
        if i in (20, 21, 22):
            assert p.model.count[0] == frozen
    assert not p.stats.get("guarded_steps") and p.model.count[0] > frozen
    assert p.metrics["all_6_n"] > 0
    p.reset()
    assert p.k == 0 and not p.pending and not p.metrics and not p.model.count.any()


def test_flat_singular_jump():
    model = ZoneRLS(3)
    x = np.ones((3, 3))
    for _ in range(20):
        model.update(x, np.zeros(3), np.ones((3, 2)))
    assert not model.count.any()
    model.P[0] = 0
    model.P[1, 1, 1] = np.nan
    model.update(x*2, np.array([0., 0., -3.]), np.ones((3, 2)))
    assert model.stats["reset_P"] == 2 and not model.count.any()
    assert np.all(np.linalg.eigvalsh(model.P) > 0)
    for i in range(300):
        model.update(x*(i%2), np.ones(3), np.ones((3, 2)))
    assert np.all(model.P.trace(axis1=1, axis2=2) <= 1.00000001)
    assert (model.beta[:, 1:] >= 0).all()


def test_command_delay():
    p = Experiment(meta(1))
    # Capteur giả ghi trạng thái trước xung nhiệt. Xung 0 chỉ hiện ở y2.
    commands = [1., -.5, .25, 0.]
    plant = reading = 296.
    pairs = []
    original = p.model.update

    def spy(x, delta, error):
        pairs.append((float(x[0, 2]), float(delta[0])))
        original(x, delta, error)

    p.model.update = spy
    for pulse in commands:
        p.get_action(np.array([reading, 306., 330., 1., 2.]))
        p.applied[-1] = (np.zeros(1), np.full(1, 296.), pulse/p.gain0, True, p.mass.copy())
        reading, plant = plant, plant + pulse
    np.testing.assert_allclose(pairs, [[1., 1.], [-.5, -.5]])
    assert p.metrics["all_1_n"] == 2


def test_enabled_only_cooling():
    p = Experiment(meta(1))
    p.enabled = True
    p.diagnostics = False
    p.get_action(np.array([300., 310., 330., 1., 2.]))
    p.model.count[:] = 120
    p.model.errors[:] = [1., .01]
    p.model.beta[:] = [.4, .1, .01]
    p.get_action(np.array([300., 310., 330., 1., 2.]))
    assert p.model.stats["blended"] == 1 and abs(p.offset[0]) <= .2
    p.get_action(np.array([285., 270., 330., 1., 2.]))
    assert p.model.stats["blended"] == 1 and not p.stats.get("guarded_steps")


def test_batch_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(bench, "preflight", lambda *_: None)
    monkeypatch.setattr(bench, "generate", lambda *_: None)
    calls = []

    def fake(starter, config, seed, steps, arm):
        calls.append(arm)
        return dict(initial_sha="a", occupancy_sha="b", action_sha=arm, stats={}, mae_sums={},
                    score=2. if arm == "v23c" else 1., comfort=0., energy=1., carbon=0.,
                    morning=0., rest=1., policy_ms=1., step_ms=1.)
    monkeypatch.setattr(bench, "run", fake)
    out = tmp_path / "out"
    for limit in (3, 0):
        summary = bench.benchmark(tmp_path, out, "confirm", limit, None, "test")
    assert calls[:4] == ["v23c"]*4 and len(calls) == 40
    assert summary["train"]["score"]["pct"] == -50
    assert summary["train"]["T6_rebased_v23c"]["pct"] == pytest.approx(-50)
    assert summary["train"]["ci95_delta"] == [-1., -1.]
    row = json.loads(next(out.glob("*v23c.json")).read_text("utf-8"))
    with pytest.raises(ValueError):
        paired([row], [dict(row, occupancy_sha="khác")])
    with pytest.raises(ValueError):
        bench.benchmark(tmp_path, out, "confirm", 0, None, "khác")


def test_fake_evaluator(tmp_path, monkeypatch):
    """Bộ phát quan sát giả có trễ, không nhập starter-kit."""
    import sys
    from research.energy.v23c_rls.rollout import run

    class Fake:
        def __init__(self):
            hvac = SimpleNamespace(vavs=["VAV_1"], get_zones_for_vav=lambda _: ["room"])
            building = SimpleNamespace(room_dict={"room": [1]},
                                       get_zone_average_temps=lambda: {"room": self.t})
            self.building = SimpleNamespace(
                simulator=SimpleNamespace(building=building, hvac=hvac),
                _occupancy=SimpleNamespace(_random_state=np.random.RandomState()),
                current_timestamp=SimpleNamespace(hour=8, minute=0))

        def action_spec(self):
            return {"continuous_action": SimpleNamespace(shape=(7,)),
                    "discrete_action": SimpleNamespace(shape=(2,))}

        def reset(self):
            self.t = 298.
            return np.array([self.t, 305., 330., 1., 2.]), {}

        def get_reward_info_and_response(self):
            return None, SimpleNamespace(normalized_productivity_regret=0., normalized_energy_cost=.1,
                                         normalized_carbon_emission=.1, total_occupancy=2.)

        def step(self, action):
            self.get_reward_info_and_response()
            old = self.t
            self.t += .01
            return np.array([old, 305., 330., 1., 2.]), -.04, False, False, {}

    evaluate = SimpleNamespace(load_hybrid_environment=lambda _: Fake(),
                               create_building_meta_data=lambda *_: meta(1), validate_action=lambda a, _: a)
    monkeypatch.setitem(sys.modules, "smart_buildings", SimpleNamespace(evaluate=evaluate))
    a, b = [run(tmp_path, tmp_path/"config.gin", 73001, 18, arm) for arm in ("v23c", "rls")]
    assert a["initial_sha"] == b["initial_sha"] and a["occupancy_sha"] == b["occupancy_sha"]
    assert a["morning"] == pytest.approx(.04) and a["rest"] == 0.
    assert a["mae_sums"]["all_6_n"] == 11 and not max(a["lag_max_k"])
