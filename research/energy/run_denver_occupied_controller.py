"""So A, C và D tại Denver 6. D chọn v6 Rule trong giờ tiện nghi công khai."""

import argparse
from contextlib import chdir
from copy import deepcopy
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from research.energy.diagnose_v6_denver import ANALYSIS_STEPS, CASE, REPLAY_WINDOWS
from research.energy.preflush_coil_rollout import compare_action, json_write
from research.energy.run_v6_geometry_pilot import (
    DATA, LOCAL, action_delta, digest, load_prior, metrics, rollout, verify_protocol,
)
from research.energy.v6_geometry_policy import candidate_factory, load_baseline, phase3_observer


LABELS = ("A", "C", "D")
PAIRS = (("C", "A"), ("D", "A"), ("D", "C"))
CHECK_STEPS = (288, 425, 443, 576, 713, 731)


def audited_variant(candidate, base, verified):
    class Audited(candidate):
        def _choose_nominal_action(self, values):
            step = self.k
            if step not in CHECK_STEPS:
                return super()._choose_nominal_action(values)
            # Chạy đúng notebook A từ cùng trạng thái điều khiển trước khi phát lệnh.
            reference = object.__new__(base)
            reference.__dict__.update(deepcopy(self.__dict__))
            expected = reference.get_action(values)
            action = super()._choose_nominal_action(values)
            compare_action(action, expected, f"D dùng v6 Rule · bước {step + 1}")
            verified.add(step)
            return action

    return Audited


def run_arm(starter, downloaded, output, label, protocol):
    case = next(item for item in protocol["cases"] if item["name"] == CASE)
    for relative, wanted in case["inputs"].items():
        if digest(starter / relative) != wanted:
            raise ValueError(f"Dữ liệu Denver lệch SHA-256 · {relative}.")
    base, submitted = load_baseline(LOCAL, downloaded, protocol)
    components = phase3_observer(protocol["phase3_commit"])
    prior, receipt = load_prior(case, protocol)
    treatment = protocol["treatment_steps"]
    options = dict(treatment_steps=treatment, prior=prior)
    verified = set()
    variant = candidate_factory(base, components, nominal_in_comfort=True, **options)
    arms = {"A": base, "C": candidate_factory(base, components, **options),
            "D": audited_variant(variant, base, verified)}
    flags = []

    def observe(env, policy, stamp, zones, info, response):
        flags.append((bool(policy.applied[-1][3]), bool(getattr(policy, "used_rls", False)),
                      sum(z.average_occupancy for z in zones)))

    # Đo tại mốc pilot 1.152 bước và chạy đủ 2.016 bước để so SHA-256 với A/C đã lưu.
    endpoints = (ANALYSIS_STEPS, protocol["endpoints"][-1])
    with chdir(starter), threadpool_limits(1):
        trace, status, correction = rollout(starter, case, protocol, arms, label, endpoints,
                                           controls=(submitted,) if label == "A" else (),
                                           observe_step=observe)
    original = next(item for item in json.loads((DATA / "results.json").read_bytes())["cases"]
                    if item["case"] == CASE)
    saved = original["arms"]["A" if label == "D" else label]
    invariants = ("initial_sha256", "occupancy_sha256", "steps")
    if label != "D":
        invariants += ("action_sha256", "observation_sha256")
    if any(status[key] != saved[key] for key in invariants):
        raise ValueError(f"Lượt {label} không tái lập trạng thái/trace Denver đã lưu.")

    now, used_rls, people = np.asarray(flags).T
    active = np.arange(len(used_rls)) < treatment
    if label == "D":
        if not np.array_equal(used_rls.astype(bool), active & ~now.astype(bool)):
            raise ValueError("D dùng sai bộ điều khiển theo lịch công khai.")
        if verified != set(CHECK_STEPS):
            raise ValueError("Chưa đối chiếu lệnh v6 Rule ở đủ các bước đã chọn.")
        if np.any((used_rls > 0) & (trace["in_shift"] > 0) & (trace["occupied"] > 0)):
            raise ValueError("D dùng RLS ở bước chấm có người trong ca.")
    slots = trace.pop("action_slots")
    tank = float(trace["tank_k"][ANALYSIS_STEPS - 1])
    original_tanks = original["endpoints"][str(ANALYSIS_STEPS)]["tank_k"]
    reference_tank = max(original_tanks[key] for key in ("A", "C"))
    if tank > reference_tank:
        raise ValueError(f"Bồn {label} nóng hơn mốc Denver đã lưu ({tank} K). Cần tính bù theo mốc chung mới.")
    for key, values in trace.items():
        if key != "zone_ahu":
            trace[key] = values[:ANALYSIS_STEPS]
    np.savez_compressed(output / f"{label}.npz", **trace, now=now[:ANALYSIS_STEPS],
                        used_rls=used_rls[:ANALYSIS_STEPS], people=people[:ANALYSIS_STEPS])
    json_write(output / f"{label}.json", dict(status=status, action_slots=slots, prior=receipt if label != "A" else None,
                                               audited_steps_1based=sorted(step + 1 for step in verified),
                                               tank_k=tank, tank_adjustment=correction(ANALYSIS_STEPS, reference_tank)))
    print(f"Đã lưu lượt {label} · đủ {status['steps']} bước.", flush=True)


def summarize(output, protocol):
    treatment = protocol["treatment_steps"]
    end = ANALYSIS_STEPS
    traces, arms = {}, {}
    for label in LABELS:
        arms[label] = json.loads((output / f"{label}.json").read_bytes())
        with np.load(output / f"{label}.npz", allow_pickle=False) as file:
            traces[label] = {key: file[key] for key in file.files}
        traces[label]["action_slots"] = arms[label].pop("action_slots")
    windows = {"full": (0, end), "treatment": (0, treatment), "recovery": (treatment, end),
               "late_14": REPLAY_WINDOWS["14"], "late_15": REPLAY_WINDOWS["15"]}
    summary = {}
    for window, (low, high) in windows.items():
        summary[window] = {key: metrics(traces[key], low, high, protocol["step_seconds"]) for key in LABELS}
    for label, arm in arms.items():
        full = summary["full"][label]
        adjustment = arm["tank_adjustment"]
        full["tank_adjustment"] = adjustment
        full["score_adjusted_mean"] = (full["score_total"] + adjustment["score"]) / end
    comparisons = {}
    for left, right in PAIRS:
        l, r = summary["full"][left], summary["full"][right]
        comparisons[f"{left}-{right}"] = {
            key: l[key] - r[key] for key in ("score_mean", "score_adjusted_mean", "score_total",
                                           "comfort_occupied", "comfort_in_shift", "cost_currency", "carbon_kg")}
        comparisons[f"{left}-{right}"]["actions"] = {
            window: action_delta(traces[left], traces[right], protocol["thresholds"], low, high)
            for window, (low, high) in windows.items()}
    late_penalty = {
        window: {label: float((traces[label]["comfort"][low:high]
                              * traces[label]["in_shift"][low:high]
                              * traces[label]["occupied"][low:high]).sum()) for label in LABELS}
        for window, (low, high) in windows.items() if window.startswith("late_")
    }
    variant = traces["D"]
    if not np.array_equal(variant["people"], traces["A"]["people"]):
        raise ValueError("Chuỗi tổng người không khớp đối chứng.")
    routing = dict(rls_treatment_steps=int(variant["used_rls"][:treatment].sum()),
                   nominal_scheduled_treatment_steps=int(variant["now"][:treatment].sum()),
                   rls_scored_occupied_steps=int((variant["used_rls"] * variant["in_shift"] * variant["occupied"]).sum()))
    first_morning = slice(246, 288)
    preflush = {label: dict(first_morning=int(trace["preflush"][first_morning].any(axis=1).sum()),
                            treatment=int(trace["preflush"][:treatment].any(axis=1).sum()),
                            recovery=int(trace["preflush"][treatment:].any(axis=1).sum()))
                for label, trace in traces.items()}
    candidate = traces["C"]
    switch = dict(first_morning_same_commands=all(
        np.array_equal(variant[key][first_morning], candidate[key][first_morning])
        for key in ("continuous", "discrete", "preflush")),
        steps_different_preflush_ahus=int(
            (variant["preflush"][:treatment] != candidate["preflush"][:treatment]).any(axis=1).sum()))
    return dict(case=CASE, seed=protocol["seed"], treatment_steps=treatment, scoring_end=end,
                arms=arms, routing=routing, preflush=preflush, preflush_d_vs_c=switch, late_penalty=late_penalty,
                metrics=summary, comparisons=comparisons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--downloaded", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--arm", choices=LABELS, help="Bỏ trống để tổng hợp các lượt đã lưu.")
    args = parser.parse_args()
    starter, output = args.starter.resolve(), args.output.resolve()
    protocol = verify_protocol(starter)
    output.mkdir(parents=True, exist_ok=True)
    if args.arm:
        if args.downloaded is None:
            parser.error("Mỗi lượt cần đường dẫn notebook Version 2 đã tải.")
        run_arm(starter, args.downloaded.resolve(), output, args.arm, protocol)
    else:
        json_write(output / "results.json", summarize(output, protocol))
        print(f"Đã tổng hợp A, C và D tại mốc {ANALYSIS_STEPS} bước.", flush=True)


if __name__ == "__main__":
    main()
