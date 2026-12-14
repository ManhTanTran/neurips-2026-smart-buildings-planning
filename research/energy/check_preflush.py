"""Kiểm tra notebook đóng gói và chấm pilot ghép cặp trước giờ có người."""

import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from threadpoolctl import threadpool_limits

from research.energy import breakdown
from research.energy.build_preflush_notebooks import BASE, SUBMISSION
from research.submission.validate_notebook import install_inference_server_stub


def load_policy(path):
    from kaggle_evaluation import smart_buildings_inference_server as server

    book = json.loads(path.read_text(encoding="utf-8"))
    cells = [cell for cell in book["cells"] if cell["cell_type"] == "code"]
    calls = []

    class LocalServer:
        def __init__(self, policy):
            assert issubclass(policy, server.Policy)
            self.policy = policy

        def run(self, *, competition_data_folder):
            assert Path(competition_data_folder).resolve() == breakdown.STARTER
            calls.append(self.policy)

    server.SmartBuildingsInferenceServer = LocalServer
    namespace = {"__name__": "notebook"}
    for i, cell in enumerate(cells):
        source = "".join(cell["source"])
        if i == 0:
            source = source.replace("/kaggle/input/competitions/neurips-2026-smart-buildings",
                                    breakdown.STARTER.as_posix())
        exec(compile(source, f"{path.name}:ô {i + 1}", "exec"), namespace)
    assert calls == [namespace["SubmissionPolicy"]]
    return calls[0], namespace


def checked(policy, obs, spec):
    from smart_buildings.evaluate import validate_action

    action = policy.get_action(obs)
    validated = validate_action(action, spec)
    for key, values in action.items():
        assert values.dtype == spec[key].dtype and np.isfinite(values).all()
        assert spec[key].contains(values)
        assert np.array_equal(values, validated[key])
    return action


def same_action(left, right):
    return all(left[key].tobytes() == value.tobytes() for key, value in right.items())


def same_ahu(left, right, policy):
    slots = [*policy.sat_slot[:policy.na], *policy.pressure_slot[:policy.na],
             *policy.recirc_slot[:policy.na], *policy.damper_slot]
    return (np.array_equal(left["continuous_action"][slots], right["continuous_action"][slots])
            and np.array_equal(left["discrete_action"][:policy.na], right["discrete_action"][:policy.na]))


def compare(case, policies, steps, seed, report_path, pilot):
    observations, spec_meta, scores, traces = [], [], {}, {}
    config = breakdown.STARTER / "smart_buildings/training_scenarios" / case / "config.gin"
    for label, cls in policies.items():
        if label != "A" and not pilot:
            continue
        action_times = []
        actions, events, occupied = [], [], []

        class Measured(cls):
            def __init__(self, meta, spec):
                super().__init__(meta, spec)
                if label == "A":
                    spec_meta.extend((meta, spec))
                self.spec = spec

            def get_action(self, obs):
                if label == "A":
                    observations.append(obs.copy())
                started = perf_counter()
                action = super().get_action(obs)
                action_times.append(perf_counter() - started)
                assert action.keys() == self.spec.keys() and all(self.spec[k].contains(v) for k, v in action.items())
                actions.append(action)
                events.append(list(getattr(self, "flush_plans", ())))
                occupied.append(bool(obs[self.now_col] > .5))
                assert not self.stats.get("guarded_steps", 0) and not self.sense_dead
                return action

        data, meta = breakdown.run(config, steps, seed, Measured)
        active = {i for i, plans in enumerate(events) if plans}
        recovery = np.array(occupied, dtype=bool)
        day_start = float(spec_meta[0]["morning_start_hour"])
        first_three_hours = recovery & (((data["hour"] - day_start) % 24.0) < 3.0)
        scores[label] = {key: float(np.mean(data[key])) for key in ("score", "comfort", "energy", "carbon")}
        scores[label].update({"seconds": meta["seconds"], "mean_ms": 1000 * float(np.mean(action_times)),
                              "p95_ms": 1000 * float(np.quantile(action_times, .95)),
                              "initial_sha": meta["initial_sha"], "occupancy_sha": meta["occupancy_sha"],
                              "action_sha": meta["action_sha"], "active_steps": len(active),
                              "episodes": sum(i - 1 not in active for i in active),
                              "occupied_steps": int(recovery.sum()),
                              "occupied_comfort": float(np.mean(data["comfort"][recovery])) if recovery.any() else None,
                              "first_three_hours": {key: float(np.mean(data[key][first_three_hours]))
                                                    for key in ("score", "comfort", "energy", "carbon")}
                              if first_three_hours.any() else None,
                              "first_three_hours_steps": int(first_three_hours.sum()),
                              "first_active": min(active, default=None)})
        traces[label] = actions
        print(f"Đã chạy {label} trên {case}, điểm {scores[label]['score']:.8f}, {len(active)} bước kích hoạt.", flush=True)

    reference = traces["A"]
    result = {"case": case, "steps": steps, "seed": seed, "rollouts": scores, "replay": {}}
    if pilot:
        for label, actions in traces.items():
            policy = policies[label](*spec_meta)
            assert all(scores[label][key] == scores["A"][key] for key in ("initial_sha", "occupancy_sha"))
            scores[label]["different_ahu_steps"] = sum(
                not same_ahu(left, right, policy) for left, right in zip(reference, actions, strict=True))
    replay = {}
    for label, cls in policies.items():
        if label == "A":
            continue
        policy = cls(*spec_meta)
        policy.PREFLUSH_ENABLED = False
        for expected, obs in zip(reference, observations, strict=True):
            assert same_action(expected, checked(policy, obs, spec_meta[1]))
        policy.PREFLUSH_ENABLED = True
        policy.reset()
        fresh = cls(*spec_meta)
        r0 = None
        if label == "C":
            from research.energy.check_preflush_r0 import R0Parity

            r0 = R0Parity(*spec_meta)
        reasons, events, choices, times = Counter(), [], [], []
        differs = 0
        for i, (expected, obs) in enumerate(zip(reference, observations, strict=True)):
            if r0 is not None:
                r0.before(policy, obs)
            started = perf_counter()
            actual = checked(policy, obs, spec_meta[1])
            times.append(perf_counter() - started)
            if r0 is not None:
                r0.after(policy, obs)
            assert not policy.stats.get("guarded_steps", 0) and not policy.sense_dead
            assert same_action(actual, checked(fresh, obs, spec_meta[1]))
            diag = dict(policy.flush_diagnostic)
            choices.append(diag)
            reasons[diag["lý_do"]] += 1
            changed = not same_ahu(expected, actual, policy)
            differs += changed
            if changed and policy.flush_plans:
                assert diag["chờ_giờ"] > 0 and actual["discrete_action"][-1] == 0
                assert not any(plan["lạnh_cơ_khí"] or plan["sưởi"] for plan in policy.flush_plans)
                events.append({"bước": i, **diag, "AHU": policy.flush_plans,
                               "suy_luận_ms": 1000 * times[-1]})
        replay[label] = choices
        result["replay"][label] = {"matched_when_disabled": steps, "matched_after_reset": steps,
                                   "different_ahu_steps": differs, "direct_steps": len(events),
                                   "first_event": events[0] if events else None, "reasons": dict(reasons),
                                   "mean_ms": 1000 * float(np.mean(times)),
                                   "p95_ms": 1000 * float(np.quantile(times, .95))}
        if r0 is not None:
            result["replay"][label]["r0_parity"] = {"steps": r0.steps, "max_error": r0.max_error}

    if "B" in replay and "C" in replay:
        differences = [{"bước": i, "B": b, "C": c} for i, (b, c) in enumerate(zip(replay["B"], replay["C"]))
                       if b["quyết_định"] != c["quyết_định"] and "lambda_mean" in c]
        result["B_C"] = {"different_decisions": len(differences),
                         "first_difference": differences[0] if differences else None}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Đã ghi kiểm tra {case} vào {report_path}.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    parser.add_argument("output", type=Path)
    parser.add_argument("--steps", type=int, default=576)
    parser.add_argument("--seed", type=int, default=72001)
    parser.add_argument("--ml", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    install_inference_server_stub()
    paths = {"A": BASE, "B": SUBMISSION / "v6_rule.ipynb"}
    if args.ml:
        paths["C"] = SUBMISSION / "v6_ml.ipynb"
    with threadpool_limits(1):
        policies = {label: load_policy(path)[0] for label, path in paths.items()}
        compare(args.case, policies, args.steps, args.seed, args.output, args.pilot)


if __name__ == "__main__":
    main()
