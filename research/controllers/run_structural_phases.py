"""Chạy sàng lọc D2 và chọn incumbent qua D3/D4 cho R3–R5."""

from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
import re
import sys

import yaml

from evaluate_structural_iteration2 import SPLIT, execute, make_manifest, scenario_inventory, verify_checksum
from evaluate_iteration2 import FULL_STEPS, P5, STARTER, check_runtime, read_json, run_lock, sha256
from r5_cold_cohort import freeze_cold_cohorts
from reset_hvac_actions import AIR, HWS, SAT, build_joint_config, joint_interactions
from run_hybrid import atomic_json
from structural_policy_gate import choose_finalists, compare, pick_incumbent
from summarize_iteration2_baselines import metrics, startup_loss

INCUMBENT = "incumbent"
P5_MEAN = "p5_mean_ablation"
CAPACITY_WEIGHTED = "hybrid_agg_capacity_weighted"
PID_BASES = {"pid_water", "reference_zone_pi", "zone_pi_offhours"}
STARTUP_P90_MAX_REGRESSION = .10  # Cùng ngưỡng đã khóa cho setback R2.4.
SMOKE_PAIRS = ("building_train_8/atlanta_1", "building_train_2/fairbanks_2")


def r2_definition(saved):
    if saved["task"] != "R2.6":
        raise ValueError("Cần controller đã khóa từ R2.6.")
    policy = saved["policy_id"]
    if policy == "hybrid_p5_selected":
        return {"family": "hybrid", "recipe": {"base": deepcopy(saved["policy"]["config"])}}
    if policy in PID_BASES:
        return {"family": policy} if policy == "pid_water" else {
            "family": policy, "config": deepcopy(saved["policy"]["config"]),
        }
    raise ValueError(f"Controller R2.6 chưa đăng ký: {policy}")


def uniform_d2_capacities():
    """Chứng minh trọng số VAV đồng nhất từ config và source đã ghim."""
    check_runtime()
    pairs, directory, receipt = scenario_inventory("D2", "scored", None)
    sources = STARTER / "smart_buildings/smart_control/simulator"
    vav, hvac = sources / "vav.py", sources / "hvac_floorplan_based.py"
    if not re.search(r"'supply_air_flowrate_setpoint':\s+smart_device.AttributeInfo\(\s*'max_air_flow_rate', float", vav.read_text(encoding="utf-8")) or (
        "max_air_flow_rate=self._vav_max_air_flow_rate" not in hvac.read_text(encoding="utf-8")
    ):
        return None
    evidence = {}
    for pair in pairs:
        path = directory / pair / "config.gin"
        config = path.read_text(encoding="utf-8")
        values = re.findall(r"(?m)^vav_max_air_flowrate[ \t]*=[ \t]*(\d+(?:\.\d+)?)[ \t]*$", config)
        bindings = re.findall(r"(?m)^[ \t]+vav_max_air_flow_rate[ \t]*=[ \t]*(.+)$", config)
        if len(values) != 1 or float(values[0]) <= 0 or bindings != ["%vav_max_air_flowrate"]:
            return None
        hvac_config = re.search(r"(?m)^sim/FloorPlanBasedHvac:\n(?:[ \t]+[^\n]*\n)+", config)
        if hvac_config is None or "vav_max_air_flow_rate = %vav_max_air_flowrate" not in hvac_config[0]:
            return None
        evidence[pair] = {"shared_vav_airflow": float(values[0]), "config_sha256": sha256(path)}
    return {
        "status": "STOP", "reason": "uniform_vav_capacity_in_every_d2_ahu",
        "scenario_receipt_sha256": sha256(receipt), "scenarios": evidence,
        "starter_source_sha256": {file.name: sha256(file) for file in (vav, hvac)},
    }


def locked_definition(path, phase):
    saved = read_json(path)
    if phase == "R3":
        return r2_definition(saved)
    previous = {"R4": "R3", "R5": "R4"}[phase]
    if saved["phase"] != previous:
        raise ValueError(f"{phase} cần incumbent đã khóa từ {previous}.")
    return deepcopy(saved["selected_definition"])


def modified(base, stage, rule):
    if stage == "r5" and base["family"] != "hybrid":
        return {"family": "pid_hvac_reset", "base": base, "components": rule}
    result = deepcopy(base)
    if stage in result["recipe"]:
        raise ValueError(f"Recipe đã có thành phần {stage}.")
    result["recipe"][stage] = rule
    return result


def candidates_for(phase, base, *, p5_mean=None):
    if phase == "R3":
        variants = [
            ("zone_p_only", "zone_p_only", {}),
            ("zone_pi_antiwindup", "zone_pi_antiwindup", {"ki_per_step": .04}),
            ("mixed_demand_coord", "mixed_demand_coord", {"heating_threshold_k": .50}),
            ("adaptive_damper", "adaptive_damper", {"min_retained_fraction": .15}),
            *[(f"hybrid_agg_{agg}", "tail_ahu", {"method": agg}) for agg in (
                "max", "p90", "capacity_weighted", "top_quartile", "mean_p90_blend"
            )],
        ]
        if base["family"] in PID_BASES:
            return {
                "zone_p_only": {"family": "pid_zone_demand", "base": base, "ki_per_step": 0.0},
                "zone_pi_antiwindup": {"family": "pid_zone_demand", "base": base, "ki_per_step": .04},
                "mixed_demand_coord": {"family": "pid_mixed_demand", "base": base, "heating_threshold_k": .50},
                "adaptive_damper": {"family": "pid_adaptive_damper", "base": base, "min_retained_fraction": .15},
                **{name: modified(p5_mean, "r3", {"kind": kind, "parameters": params})
                   for name, kind, params in variants if kind == "tail_ahu"},
            }
    elif phase == "R4":
        variants = [
            ("schedule_precondition", "schedule_precondition", {}),
            ("offhours_setback", "offhours_setback", {"eco_margin_k": .25}),
            ("bounded_trend_rule", "bounded_trend_rule", {}),
        ]
        if base["family"] != "hybrid":
            return {name: {"family": f"pid_{kind}", "base": base, **params} for name, kind, params in variants}
    elif phase == "R5":
        return {name: modified(base, "r5", [name]) for name in (SAT, AIR, HWS)}
    else:
        raise ValueError(f"Phase không hợp lệ: {phase}")
    return {
        name: modified(base, phase.lower(), {"kind": kind, "parameters": params})
        for name, kind, params in variants
    }


def smoke_before_d2(path, phase, definitions, workers):
    path = path / "smoke"
    study = {
        "task": phase, "kind": "smoke", "group": "D0", "steps": 12,
        "policies": definitions, "pairs": list(SMOKE_PAIRS),
    }
    with run_lock(path / "run.lock"):
        target = path / "manifest.json"
        manifest = make_manifest("smoke", study)
        if target.exists() and read_json(target) != manifest:
            raise ValueError("Code hoặc cấu hình smoke khác manifest đã khóa.")
        if not target.exists():
            atomic_json(target, manifest)
        manifest_hash = sha256(target)
        result = execute(path, manifest, manifest_hash, workers)
        output = path / "results.json"
        atomic_json(output, result)
    return {"count": result["validated_count"], "manifest_sha256": manifest_hash, "results_sha256": sha256(output)}


def run_study(path, phase, group, definitions, workers, *, provenance=None):
    manifest_path = path / "manifest.json"
    study = {"task": phase, "kind": "scored", "group": group, "steps": FULL_STEPS, "policies": definitions}
    if provenance is not None:
        study["provenance"] = provenance
    with run_lock(path / "run.lock"):
        manifest = make_manifest(path.name, study)
        if manifest_path.is_file() and read_json(manifest_path) != manifest:
            raise ValueError(f"Manifest đã khóa khác cấu hình chạy hiện tại: {manifest_path}")
        if not manifest_path.is_file():
            atomic_json(manifest_path, manifest)
        smoke = smoke_before_d2(path, phase, definitions, workers) if group == "D2" else None
        result = execute(path, manifest, sha256(manifest_path), workers)
        if phase in {"R4", "R5"}:
            startup = {policy: {} for policy in definitions}
            for row in result["episodes"]:
                pair = row["scenario"]
                startup[row["policy_id"]][pair] = startup_loss(row, path, Path(manifest["scenario_root"]), pair)
            result["startup_per_scenario"] = startup
        atomic_json(path / "results.json", result)
    scores = {policy: item["per_scenario"] for policy, item in result["metrics"].items()}
    return scores, result, {
        "run_directory": str(path), "manifest_sha256": sha256(manifest_path),
        "results_sha256": sha256(path / "results.json"), "smoke": smoke,
    }


def startup_p90_gate(incumbent, candidate):
    if set(incumbent) != set(candidate):
        raise ValueError("Thiếu cặp startup cho gate setback.")
    pairs = [pair for pair in incumbent if incumbent[pair] is not None and candidate[pair] is not None]
    base = metrics({p: incumbent[p] for p in pairs})["p90"] if pairs else None
    trial = metrics({p: candidate[p] for p in pairs})["p90"] if pairs else None
    return {
        "pass": bool(pairs) and trial <= base * (1 + STARTUP_P90_MAX_REGRESSION),
        "pair_count": len(pairs), "incumbent": base, "candidate": trial,
        "max_relative_regression": STARTUP_P90_MAX_REGRESSION,
    }


def r4_task_gates(phase, policies, result):
    if phase != "R4":
        return {}
    gates = {}
    if "offhours_setback" in policies:
        startup = result["startup_per_scenario"]
        gates["offhours_setback"] = {"startup_p90": startup_p90_gate(startup[INCUMBENT], startup["offhours_setback"])}
    trend = "bounded_trend_rule"
    if trend not in policies:
        return gates
    rates = {policy: {} for policy in (INCUMBENT, trend)}
    for row in result["episodes"]:
        policy, pair = row["policy_id"], row["scenario"]
        if policy in rates:
            info = row["diagnostics"]
            observations = row["steps"] * info["ahu_count"]
            count = info["ahu_short_reversals"]
            if pair in rates[policy] or not 0 <= count <= observations or not observations:
                raise ValueError("Telemetry bật/tắt AHU không hợp lệ.")
            rates[policy][pair] = 1000 * count / observations
    if not rates[INCUMBENT] or set(rates[trend]) != set(rates[INCUMBENT]):
        raise ValueError("Thiếu cặp telemetry bật/tắt AHU cho R4.3.")
    base, trial = (metrics(rates[policy])["p90"] for policy in (INCUMBENT, trend))
    gates[trend] = {"ahu_short_reversals_p90": {
        "pass": trial <= base, "pair_count": len(rates[trend]), "incumbent": base, "candidate": trial,
        "unit": "short_reversals_per_1000_ahu_steps",
    }}
    return gates


def r5_task_gates(policies, scores, result, protocol, group, cold_cohorts):
    if not cold_cohorts:
        raise ValueError("Nhóm lạnh R5 cần được khóa trước khi chạy.")
    cold_pairs = cold_cohorts["groups"][group]["pairs"]
    startup = result["startup_per_scenario"]
    gates = {}
    for name, definition in policies.items():
        components = definition["recipe"]["r5"] if definition["family"] == "hybrid" else definition["components"]
        episodes = [row for row in result["episodes"] if row["policy_id"] == name]
        if len(episodes) != len(scores[name]) or {row["scenario"] for row in episodes} != set(scores[name]):
            raise ValueError(f"Telemetry R5 thiếu cặp ghép: {name}.")
        counts = {part: sum(row["diagnostics"]["reset_counts"].get(part, 0) for row in episodes) for part in components}
        gates[name] = {"reset_changed_action": {"pass": all(value > 0 for value in counts.values()), "counts": counts}}
        if HWS in components:
            cold = compare(
                {pair: scores[name][pair] for pair in cold_pairs},
                {pair: scores[INCUMBENT][pair] for pair in cold_pairs}, protocol, group=group,
            )
            gates[name].update(cold_cohort=cold, startup_p90=startup_p90_gate(startup[INCUMBENT], startup[name]))
    return gates


def evaluate_finalists(scores, finalists, references, protocol, group, task_gates):
    result = {}
    for policy in finalists:
        incumbent_gate = compare(scores[policy], scores[INCUMBENT], protocol, group=group)
        reference = references[policy]
        if reference != INCUMBENT:
            ablation = compare(scores[policy], scores[reference], protocol, group=group)
            incumbent_gate["ablation_reference"] = reference
            incumbent_gate["ablation"] = ablation
            incumbent_gate["pass"] = incumbent_gate["pass"] and ablation["pass"]
        if policy in task_gates:
            incumbent_gate["task_gates"] = task_gates[policy]
            incumbent_gate["pass"] = incumbent_gate["pass"] and all(gate["pass"] for gate in task_gates[policy].values())
        result[policy] = incumbent_gate
    return result


def select_phase(phase, base, protocol, run_group, *, p5_mean=None, capacity_evidence=None, cold_cohorts=None):
    policies = candidates_for(phase, base, p5_mean=p5_mean)
    supplementary, stopped = {}, {}
    if phase == "R3" and capacity_evidence:
        stopped[CAPACITY_WEIGHTED] = capacity_evidence
        del policies[CAPACITY_WEIGHTED]
    if phase == "R4" and base["family"] != "hybrid":
        prior = base.get("base", base)
        if prior["family"] == "zone_pi_offhours" and prior["config"]["eco_margin_k"] == .25:
            stopped["offhours_setback"] = {"status": "STOP", "reason": "incumbent_already_has_same_setback_rule"}
            del policies["offhours_setback"]
    reference = dict.fromkeys(policies, INCUMBENT)
    if phase == "R3":
        reference["zone_pi_antiwindup"] = "zone_p_only"
        if base["family"] in PID_BASES:
            if CAPACITY_WEIGHTED in policies:
                raise ValueError("Thiếu suất D2 để chấm đồng thời P5 mean và tất cả biến thể R3.")
            supplementary[P5_MEAN] = p5_mean
            for policy in policies:
                if policy.startswith("hybrid_agg_"):
                    reference[policy] = P5_MEAN
    d2, result_d2, v2 = run_group("d2", "D2", {INCUMBENT: base, **policies, **supplementary})
    candidate_scores = {p: d2[p] for p in policies}
    task_gates = r4_task_gates(phase, policies, result_d2)
    joint_effect = None
    phases_used = {"D2": v2}
    if phase == "R5":
        task_gates = r5_task_gates(policies, d2, result_d2, protocol, "D2", cold_cohorts)
        preliminary = choose_finalists(d2[INCUMBENT], candidate_scores, reference, protocol, task_gates=task_gates)
        enabled = build_joint_config({
            name: value["incumbent"]["pass"] and all(gate["pass"] for gate in task_gates[name].values())
            for name, value in preliminary["comparisons"].items()
        })
        if enabled:
            policy = "joint_hvac_reset"
            policies[policy] = modified(base, "r5", list(enabled))
            joint_d2, joint_result, joint_receipt = run_group("d2_joint", "D2", {policy: policies[policy]})
            joint_result["startup_per_scenario"][INCUMBENT] = result_d2["startup_per_scenario"][INCUMBENT]
            task_gates.update(r5_task_gates(
                {policy: policies[policy]}, {INCUMBENT: d2[INCUMBENT], **joint_d2}, joint_result,
                protocol, "D2", cold_cohorts,
            ))
            candidate_scores[policy] = joint_d2[policy]
            reference[policy] = INCUMBENT
            phases_used["D2_joint"] = joint_receipt
            joint_effect = joint_interactions(d2[INCUMBENT], joint_d2[policy], candidate_scores, enabled)
    screen = choose_finalists(
        d2[INCUMBENT], candidate_scores, reference, protocol,
        reference_scores={name: d2[name] for name in supplementary},
        task_gates=task_gates,
    )
    finalists = screen["finalists"]
    d3_gates, d4_gates = {}, {}
    if finalists:
        definitions = {**policies, **supplementary}
        to_compare = {INCUMBENT: base, **{policy: definitions[policy] for policy in screen["deep_policies"]}}
        d3, result_d3, phases_used["D3"] = run_group("d3", "D3", to_compare)
        d4, result_d4, phases_used["D4"] = run_group("d4", "D4", to_compare)
        deep = {policy: policies[policy] for policy in finalists}
        for group, scores, details, gates in (("D3", d3, result_d3, d3_gates), ("D4", d4, result_d4, d4_gates)):
            phase_gates = r5_task_gates(deep, scores, details, protocol, group, cold_cohorts) if phase == "R5" else r4_task_gates(phase, finalists, details)
            gates.update(evaluate_finalists(scores, finalists, reference, protocol, group, phase_gates))
    picked = pick_incumbent(INCUMBENT, finalists, d3_gates, d4_gates)
    return {
        "phase": phase, "selected_policy": picked,
        "selected_definition": base if picked == INCUMBENT else policies[picked],
        "prior_definition": base, "policy_definitions": policies, "ablation_definitions": supplementary,
        "stopped_before_d2": stopped,
        "screen": screen, "d3": d3_gates, "d4": d4_gates, "joint_interaction_by_pair": joint_effect,
        "candidate_count_d2": len(candidate_scores), "finalist_count": len(finalists), "evidence": phases_used,
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("R3", "R4", "R5"), required=True)
    parser.add_argument("--locked-base", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    base = locked_definition(args.locked_base, args.phase)
    split_hash = verify_checksum(SPLIT)
    protocol = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))["protocol"]
    run = args.run_root.resolve()
    with run_lock(run / "phase.lock"):
        provenance = {
            "prior_lock_sha256": sha256(args.locked_base),
            "gate_source_sha256": {
                name: sha256(Path(__file__).with_name(name))
                for name in ("run_structural_phases.py", "structural_policy_gate.py")
            },
        }
        p5_mean = None
        capacity_evidence = None
        cold_cohorts = None
        if args.phase == "R3":
            p5_mean = {"family": "hybrid", "recipe": {"base": yaml.safe_load(P5.read_text(encoding="utf-8"))["controller"]}}
            if base["family"] == "hybrid" and base != p5_mean:
                raise ValueError("Controller Hybrid R2.6 khác P5 mean đã khóa.")
            capacity_evidence = uniform_d2_capacities()
            provenance.update(p5_config_sha256=sha256(P5), capacity_weighted_preflight=capacity_evidence)
        if args.phase in {"R4", "R5"}:
            provenance["startup_gate"] = {
                "max_p90_relative_regression": STARTUP_P90_MAX_REGRESSION,
                "sources_sha256": {name: sha256(Path(__file__).with_name(name)) for name in (
                    "analyze_iteration2_failures.py", "summarize_iteration2_baselines.py",
                )},
            }
        if args.phase == "R5":
            cold_cohorts = freeze_cold_cohorts()
            provenance["cold_cohorts"] = cold_cohorts
            provenance["gate_source_sha256"]["r5_cold_cohort.py"] = sha256(Path(__file__).with_name("r5_cold_cohort.py"))
        report = select_phase(args.phase, base, protocol, lambda name, group, definitions: run_study(
            run / name, args.phase, group, definitions, args.workers, provenance=provenance,
        ), p5_mean=p5_mean, capacity_evidence=capacity_evidence, cold_cohorts=cold_cohorts)
        report.update(
            split_sha256=split_hash, prior_lock_sha256=provenance["prior_lock_sha256"],
            gate_source_sha256=provenance["gate_source_sha256"],
        )
        if args.output.is_file() and read_json(args.output) != report:
            raise ValueError(f"Không ghi đè quyết định đã khóa: {args.output}")
        atomic_json(args.output, report)
        print(f"{args.phase}: chọn {report['selected_policy']}.")


if __name__ == "__main__":
    main()
