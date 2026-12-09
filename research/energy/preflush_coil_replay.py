"""Đối chiếu lệnh cuối của công tắc PW với các notebook đã nộp."""

from hashlib import sha256

import numpy as np

from research.energy.run_coil_hot_water_pilot import action_bytes, check_action
from research.energy.preflush_coil_rollout import compare_action


SWITCHES = {"A": (False, False), "P": (True, False), "W": (False, True), "PW": (True, True)}


def configure(policy, label):
    policy.PREFLUSH_ENABLED, policy.USE_COIL_HOT_WATER = SWITCHES[label]


def verify_trace(env, meta, spec, trace, arm, references, combined_type, boundary):
    combined = {label: combined_type(meta, spec) for label in SWITCHES}
    reference = {label: cls(meta, spec) for label, cls in references.items()}
    for label, policy in combined.items():
        configure(policy, label)
    actual = combined[arm]
    water = actual.water_slot[0]
    nonwater = np.arange(actual.n_continuous) != water
    ahu = [*actual.sat_slot[:actual.na], *actual.pressure_slot[:actual.na],
           *actual.recirc_slot[:actual.na], *actual.damper_slot]
    n = len(trace["observation"])
    p_effect = np.zeros(n, dtype=bool)
    w_effect = np.zeros(n, dtype=bool)
    replayed = sha256()

    for step, obs in enumerate(trace["observation"]):
        if step == boundary:
            for policy in (*combined.values(), *reference.values()):
                configure(policy, "A")
        actions = {label: check_action(policy, obs, spec, env)[0] for label, policy in combined.items()}
        for label, policy in reference.items():
            compare_action(actions[label], check_action(policy, obs, spec, env)[0], f"{arm}/{label}, bước {step}")
        compare_action(actions[arm], {"continuous_action": trace["continuous"][step],
                                     "discrete_action": trace["discrete"][step]},
                       f"{arm}/lượt vòng kín, bước {step}")
        for with_w, without_w in (("W", "A"), ("PW", "P")):
            left, right = actions[with_w], actions[without_w]
            if (left["continuous_action"][nonwater].tobytes() != right["continuous_action"][nonwater].tobytes()
                    or left["discrete_action"].tobytes() != right["discrete_action"].tobytes()):
                raise ValueError(f"4C đổi lệnh ngoài điểm đặt nước nóng ở bước {step}.")
            if combined[with_w].coil_changed != (left["continuous_action"][water] != right["continuous_action"][water]):
                raise ValueError(f"Cờ đổi lệnh 4C lệch lệnh cuối ở bước {step}.")

        without_p = "W" if SWITCHES[arm][1] else "A"
        left, right = actions[arm], actions[without_p]
        ahu_changed = (left["continuous_action"][ahu].tobytes() != right["continuous_action"][ahu].tobytes()
                       or left["discrete_action"][:actual.na].tobytes() != right["discrete_action"][:actual.na].tobytes())
        p_effect[step] = bool(actual.flush_plans) and ahu_changed
        w_effect[step] = actual.coil_changed
        if (bool(trace["p_plan"][step]) != bool(actual.flush_plans) or trace["w_changed"][step] != w_effect[step]):
            raise ValueError(f"Replay lệch telemetry kích hoạt ở bước {step}.")
        replayed.update(b"".join(action_bytes(left)))

    configure(actual, arm)
    actual.reset()
    reset_digest = sha256()
    for step, obs in enumerate(trace["observation"]):
        if step == boundary:
            configure(actual, "A")
        action = check_action(actual, obs, spec, env)[0]
        reset_digest.update(b"".join(action_bytes(action)))
    if reset_digest.digest() != replayed.digest():
        raise ValueError(f"Reset không tái lập lệnh của nhánh {arm}.")
    trace.update(p_effect=p_effect, w_effect=w_effect)
    return dict(steps=n, action_sha256=replayed.hexdigest(), reset=True,
                parity={"tắt cả hai": n, "chỉ P": n, "chỉ W": n, "lệnh vòng kín": n})
