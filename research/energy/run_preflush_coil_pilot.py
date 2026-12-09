"""Đo pilot PW theo manifest đã khóa và chọn cửa sổ hồi phục chung."""

import argparse
from contextlib import chdir
from datetime import datetime, timedelta
import gc
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np
from smart_buildings import evaluate
from threadpoolctl import threadpool_limits

from research.energy.preflush_coil_policy import ROOT, digest, load_arms
from research.energy.preflush_coil_replay import verify_trace
from research.energy.preflush_coil_rollout import json_write, make_env, rollout
from research.energy.run_coil_hot_water_pilot import J_PER_KWH


MANIFEST = ROOT / "experiments/energy/preflush-coil/manifest.json"


def telemetry(trace, mask, step_seconds):
    selected = {key: trace[key][mask] for key in (
        "fan_w", "cooling_w", "pump_w", "gas_w", "coil_model_w", "coil_physical_w",
        "carbon_kg", "comfort", "energy", "carbon", "score", "in_shift", "p_effect", "w_effect")}
    n = int(mask.sum())
    kwh_factor = step_seconds / J_PER_KWH
    return {
        "steps": n,
        "in_shift_steps": int(selected["in_shift"].sum()),
        "comfort_in_shift": (float(selected["comfort"][selected["in_shift"]].mean())
                             if selected["in_shift"].any() else None),
        **{key + "_mean": float(selected[key].mean()) if n else None
           for key in ("comfort", "energy", "carbon", "score")},
        **{key.removesuffix("_w") + "_kwh": float(selected[key].sum() * kwh_factor)
           for key in ("fan_w", "cooling_w", "pump_w", "gas_w", "coil_model_w", "coil_physical_w")},
        "carbon_kg": float(selected["carbon_kg"].sum()), "score_total": float(selected["score"].sum()),
        "p_changed_steps": int(selected["p_effect"].sum()), "w_changed_steps": int(selected["w_effect"].sum()),
    }


def verify_inputs(starter, case, protocol):
    if not case["name"].startswith("building_train_") or protocol["seed"] == 17321:
        raise ValueError("Ca hoặc seed nằm ngoài thiết kế train.")
    git = ["git", "-C", str(starter)]
    head = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    subprocess.run([*git, "diff", "--quiet", "HEAD", "--", "smart_buildings"], check=True)
    if head != protocol["starter_commit"]:
        raise ValueError("Commit starter-kit lệch thiết kế đã khóa.")
    if Path(evaluate.__file__).resolve() != (starter / "smart_buildings/evaluate.py").resolve():
        raise ValueError("Môi trường đang import simulator khác starter-kit đã khóa.")
    for relative, wanted in case["inputs"].items():
        if digest(starter / relative) != wanted:
            raise ValueError(f"SHA-256 dữ liệu ca lệch manifest · {relative}.")


def activation(trace, threshold):
    return trace["w_effect"] & (trace["coil_model_w"] > threshold["coil_w"]) & (trace["pump_w"] > threshold["pump_w"])


def cycle_measurements(traces, case, protocol):
    timing = traces["A"]["in_shift"]
    delta = timedelta(seconds=protocol["step_seconds"])
    first = datetime.fromisoformat(case["start"])
    cycles = []
    for opening in np.flatnonzero(timing[1:] & ~timing[:-1]) + 1:
        if opening >= protocol["treatment_steps"]:
            break
        before = slice(max(0, opening - 42), opening)
        full = slice(before.start, min(opening + 156, protocol["treatment_steps"]))
        first_three = slice(opening, opening + 36)
        candidate = traces["PW"]
        p_count = int(candidate["p_effect"][before].sum())
        w_count = int(activation(candidate, protocol["thresholds"])[full].sum())
        deltas = {}
        for with_p, without_p in (("P", "A"), ("PW", "W")):
            for name in ("coil_model_w", "coil_physical_w"):
                change = traces[with_p][name][first_three] - traces[without_p][name][first_three]
                deltas[f"{with_p}-{without_p}:{name}"] = {
                    "delta_kwh": float(change.sum() * delta.total_seconds() / J_PER_KWH),
                    "steps_abs_delta_gt_1w": int((np.abs(change) > protocol["thresholds"]["coil_w"]).sum()),
                }
        cycles.append(dict(shift_start=(first + int(opening) * delta).isoformat(sep=" "),
                           pw_p_before_steps=p_count, pw_w_under_load_steps=w_count,
                           pw_both_in_cycle=bool(p_count and w_count), first_three_hours=deltas))
    return cycles


def summarize(traces, statuses, makeup, case, protocol, end):
    indices = np.arange(len(traces["A"]["score"]))
    in_treatment = indices < protocol["treatment_steps"]
    window = indices < end
    reference_tank = max(trace["water_after_k"][end-1] for trace in traces.values())
    results = {}
    for arm, trace in traces.items():
        masks = {
            "total": window,
            "before_shift": in_treatment & trace["pre_shift"],
            "in_shift": in_treatment & trace["in_shift"],
            "other_treatment": in_treatment & ~trace["pre_shift"] & ~trace["in_shift"],
            "recovery": window & ~in_treatment,
        }
        phases = {phase: telemetry(trace, mask, protocol["step_seconds"]) for phase, mask in masks.items()}
        gas_kwh, score_total = makeup[arm](end, reference_tank)
        results[arm] = dict(phases=phases, gas_makeup_kwh=gas_kwh,
                            gas_adjusted_kwh=phases["total"]["gas_kwh"] + gas_kwh,
                            score_makeup_total=score_total,
                            score_adjusted_total=phases["total"]["score_total"] + score_total,
                            score_adjusted_mean=phases["total"]["score_mean"] + score_total / end,
                            water_recovery_start_k=float(trace["water_before_k"][protocol["treatment_steps"]]),
                            water_end_k=float(trace["water_after_k"][end-1]),
                            water_end_vs_a_k=float(trace["water_after_k"][end-1] - traces["A"]["water_after_k"][end-1]),
                            w_under_load_steps=int(activation(trace, protocol["thresholds"])[window].sum()),
                            occupancy_sha256=sha256(trace["occupancy"][window].tobytes()).hexdigest(),
                            **statuses[arm])
    elapsed = timedelta(seconds=end * protocol["step_seconds"])
    return dict(end_time=(datetime.fromisoformat(case["start"]) + elapsed).isoformat(sep=" "),
                water_spread_k=reference_tank - min(arm["water_end_k"] for arm in results.values()), arms=results)


def run_case(starter, preflush, case, protocol, output, extended):
    verify_inputs(starter, case, protocol)
    references, combined = load_arms(protocol, preflush)
    all_arms = {**references, "PW": combined}
    traces, statuses, makeup = {}, {}, {}
    endpoints = protocol["endpoints"] if extended else protocol["endpoints"][:1]
    stop = endpoints[-1]
    with chdir(starter), threadpool_limits(1):
        for arm, cls in all_arms.items():
            traces[arm], statuses[arm], makeup[arm] = rollout(starter, case, protocol, arm, cls, stop)
            for key in ("initial_sha256", "initial_water_k", "tank_j_per_k"):
                if statuses[arm][key] != statuses["A"][key]:
                    raise ValueError(f"{arm} lệch {key} tại {case['name']}.")
            for key in ("occupancy", "in_shift", "pre_shift", "oat_k"):
                if not np.array_equal(traces[arm][key], traces["A"][key]):
                    raise ValueError(f"{arm} lệch {key} tại {case['name']}.")
            gc.collect()

        env, meta, spec = make_env(starter, case, protocol)
        for arm, trace in traces.items():
            print(f"{case['name']} · đang đối chiếu lệnh và reset nhánh {arm}.", flush=True)
            statuses[arm]["replay"] = verify_trace(env, meta, spec, trace, arm, references, combined,
                                                  protocol["treatment_steps"])
            trace_path = output / f"{arm}.npz"
            np.savez_compressed(trace_path, **trace)
            statuses[arm]["trace_sha256"] = digest(trace_path)

    cycles = cycle_measurements(traces, case, protocol)
    return dict(case=case["name"], start=case["start"], cycles=cycles,
                endpoints={str(end): summarize(traces, statuses, makeup, case, protocol, end) for end in endpoints},
                manifest_sha256=digest(MANIFEST))


def score_metrics(arms):
    metrics = {}
    for adjusted in (False, True):
        key = "adjusted" if adjusted else "raw"
        points = {name: arm["score_adjusted_mean"] if adjusted else arm["phases"]["total"]["score_mean"]
                  for name, arm in arms.items()}
        best_single = min(points["P"], points["W"])
        metrics[key] = {
            **{f"PW-{ref}": points["PW"] - points[ref] for ref in ("A", "P", "W")},
            "interaction": points["PW"] - points["P"] - points["W"] + points["A"],
            "relative_vs_best_single": (points["PW"] - best_single) / best_single,
        }
    comfort = {name: arm["phases"]["total"]["comfort_in_shift"] for name, arm in arms.items()}
    metrics["comfort_delta_vs_best_single"] = comfort["PW"] - min(comfort["P"], comfort["W"])
    return metrics


def aggregate(output, protocol):
    paths = [output / case["name"].replace("/", "__") / "case.json" for case in protocol["cases"]]
    collected = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    if any(case["manifest_sha256"] != digest(MANIFEST) for case in collected):
        raise ValueError("Kết quả từng ca lệch manifest.")
    candidates = [end for end in protocol["endpoints"] if all(str(end) in case["endpoints"] for case in collected)]
    threshold = protocol["thresholds"]
    spread = {end: max(case["endpoints"][str(end)]["water_spread_k"] for case in collected) for end in candidates}
    first_aligned = next((end for end, value in spread.items() if value < threshold["tank_k"]), None)
    if first_aligned is None and candidates[-1] < protocol["endpoints"][-1]:
        json_write(output / "extension.json", dict(extend=True, tank_spread_k=spread))
        print("Cần kéo dài hồi phục cho cả bốn nhánh ở mọi ca.", flush=True)
        return

    end = first_aligned or candidates[-1]
    cases = []
    for case in collected:
        point = case["endpoints"][str(end)]
        cases.append(dict(case=case["case"], start=case["start"], cycles=case["cycles"], **point,
                          deltas=score_metrics(point["arms"])))
    average = {mode: {ref: float(np.mean([case["deltas"][mode][ref] for case in cases]))
                      for ref in ("PW-A", "PW-P", "PW-W", "interaction")}
               for mode in ("raw", "adjusted")}
    modes = tuple(average)
    checks = dict(
        both_in_cycle=any(cycle["pw_both_in_cycle"] for case in cases for cycle in case["cycles"]),
        paired_score=all(average[mode][f"PW-{ref}"] < -threshold["score_mean"]
                         for mode in modes for ref in ("A", "P", "W")),
        comfort=all(case["deltas"]["comfort_delta_vs_best_single"] <= threshold["comfort_mean"] for case in cases),
        worst_case=all(case["deltas"][mode]["relative_vs_best_single"] <= threshold["relative_max"]
                       for case in cases for mode in modes),
        tank_recovered=first_aligned is not None,
    )
    result = dict(manifest_sha256=digest(MANIFEST), endpoint_steps=end, tank_spread_k=spread,
                  cases=cases, paired_mean=average, checks=checks, passed=all(checks.values()))
    json_write(output / "results.json", result)
    print(f"Pilot {'đạt' if result['passed'] else 'không đạt'}. Kết quả đã ghi tại {output / 'results.json'}.",
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path)
    parser.add_argument("--preflush", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", help="Tên một ca đã khóa. Bỏ trống để tổng hợp.")
    parser.add_argument("--extended", action="store_true")
    args = parser.parse_args()
    protocol = json.loads(MANIFEST.read_text(encoding="utf-8"))
    output = args.output.resolve()
    for path, wanted in protocol["code_sha256"].items():
        if digest(ROOT / path) != wanted:
            raise ValueError(f"Mã chạy lệch manifest tại {path}.")
    if not args.case:
        aggregate(output, protocol)
        return
    case = next(case for case in protocol["cases"] if case["name"] == args.case)
    destination = output / case["name"].replace("/", "__")
    destination.mkdir(parents=True, exist_ok=False)
    result = run_case(args.starter.resolve(), args.preflush.resolve(), case, protocol, destination, args.extended)
    json_write(destination / "case.json", result)
    print(f"Đã hoàn tất bốn nhánh của {args.case}.", flush=True)


if __name__ == "__main__":
    main()
