"""Chỉ gọi trên Kaggle CPU. Kiểm tra độ trễ và reward ở phía chấm điểm."""
from contextlib import chdir
from hashlib import sha256
import random
from time import perf_counter

import numpy as np

from .policy import V23c, Experiment, verify
from .metrics import PARTS


def validate(action, spec):
    for key, bounds in (("continuous_action", (-1, 1)), ("discrete_action", (0, 1))):
        v = action[key]
        if (v.shape != tuple(spec[key].shape) or not np.isfinite(v).all()
                or v.min() < bounds[0] or v.max() > bounds[1]
                or (key == "discrete_action" and not np.isin(v, [0, 1]).all())):
            raise ValueError(f"Lệnh không hợp lệ ở {key}.")


def before_step(sim):
    # Tính độc lập tín hiệu VAV từ trạng thái trước lệnh, chỉ để kiểm định.
    temp = sim.building.get_zone_average_temps()
    out = []
    for v in sim.hvac.vavs:
        rooms = [z for z in sim.hvac.get_zones_for_vav(v) if z in temp]
        out.append(np.average([temp[z] for z in rooms],
                              weights=[len(sim.building.room_dict[z]) for z in rooms]))
    return np.sort(out)


def run(starter, config, seed, steps, arm):
    from smart_buildings import evaluate
    random.seed(1701)
    np.random.seed(1701)
    people, actions = sha256(), sha256()
    with chdir(starter):
        env = evaluate.load_hybrid_environment(config)
        env.metrics_path = None
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, config.parent)
        if arm == "v23c":
            policy, shadow = V23c(meta, spec), Experiment(meta, spec)
            verify(shadow)
        else:
            policy, shadow = Experiment(meta, spec), None
            policy.enabled, policy.diagnostics = True, False
        verify(policy)
        env.building._occupancy._random_state.seed(seed)
        obs, _ = env.reset()
        initial = sha256(obs.tobytes()).hexdigest()
        original = env.get_reward_info_and_response
        captured = []

        def capture():
            info, resp = original()
            captured.append(resp)
            return info, resp

        env.get_reward_info_and_response = capture
        trace = []
        lag = []
        elapsed = shadow_time = 0.
        start = perf_counter()
        for i in range(steps):
            stamp = env.building.current_timestamp
            hour = stamp.hour + stamp.minute/60
            if i < 12:
                before = before_step(env.building.simulator)
            previous = obs.copy()
            clock = perf_counter()
            raw = policy.get_action(obs)
            elapsed += perf_counter() - clock
            validate(raw, spec)
            action = evaluate.validate_action(raw, spec)
            for value in action.values():
                actions.update(value.tobytes())
            captured.clear()
            obs, reward, done, truncated, _ = env.step(action)
            if i < 12:
                measured = np.sort(policy._zone_temperatures(np.asarray(obs, float).reshape(-1)))
                lag.append(float(np.max(np.abs(measured-before))))
                if not lag[-1] < 1e-3:
                    raise ValueError(f"Sai độ trễ VAV tại bước {i}, sai số {lag[-1]} K.")
            if shadow is not None:
                clock = perf_counter()
                other = shadow.get_action(previous)
                shadow_time += perf_counter() - clock
                assert all(other[k].tobytes() == raw[k].tobytes() for k in raw)
            if policy.stats.get("guarded_steps") or (shadow and shadow.stats.get("guarded_steps")):
                raise RuntimeError(f"Policy đã dùng lệnh dự phòng ở bước {i}.")
            if ((done or truncated) and i+1 < steps) or len(captured) != 1:
                raise RuntimeError(f"Thiếu bước hoặc reward tại {i+1}/{steps}.")
            r = captured[0]
            parts = [-.6*r.normalized_productivity_regret, .2*r.normalized_energy_cost,
                     .2*r.normalized_carbon_emission]
            assert np.isclose(sum(parts), -reward, atol=1e-8, rtol=1e-6)
            people.update(np.float64(r.total_occupancy).tobytes())
            trace.append([hour, reward, *parts])
        seconds = perf_counter()-start
    a = np.asarray(trace, float)
    assert np.isfinite(a).all()
    morning = (a[:, 0] >= 6) & (a[:, 0] < 10)
    audit = shadow or policy
    return dict(initial_sha=initial, occupancy_sha=people.hexdigest(), action_sha=actions.hexdigest(),
                score=float(abs(a[:, 1].mean())), morning=float(-a[morning, 1].sum()/steps),
                rest=float(-a[~morning, 1].sum()/steps), **dict(zip(PARTS, a[:, 2:].mean(0).tolist())),
                policy_ms=1000*elapsed/steps, step_ms=1000*(seconds-shadow_time)/steps,
                shadow_ms=1000*shadow_time/steps, lag_max_k=lag, stats=dict(audit.model.stats),
                mae_sums=dict(audit.metrics), zones=policy.nz)
