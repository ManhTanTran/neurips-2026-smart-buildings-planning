from run_structural_phases import AIR, CAPACITY_WEIGHTED, HWS, INCUMBENT, P5_MEAN, SAT, candidates_for, select_phase

BASE = {"family": "hybrid", "recipe": {"base": {"aggregation": "mean", "reheat_mode": "binary"}}}
RULES = {
    "primary_min_relative_improvement": .05,
    "p90_max_relative_regression": .05,
    "worst_max_relative_regression": .10,
}


def cycling_rows(definitions, pair, counts=None):
    return [{
        "policy_id": name, "scenario": pair, "steps": 8640,
        "diagnostics": {"ahu_count": 2, "ahu_short_reversals": (counts or {}).get(name, 0)},
    } for name in definitions]


def test_r3_screens_nine_and_validates_at_most_two_deeper():
    calls = []
    scores = {
        INCUMBENT: 1., "hybrid_agg_max": .7, "hybrid_agg_p90": .8,
        "zone_p_only": .84, "zone_pi_antiwindup": .78,
    }

    def run(_study, group, definitions):
        calls.append((group, set(definitions)))
        count = {"D2": 8, "D3": 30, "D4": 18}[group]
        by_policy = {
            name: {f"building_{i}/weather": scores.get(name, 1.) for i in range(count)}
            for name in definitions
        }
        if group == "D4":
            by_policy["hybrid_agg_max"]["building_0/weather"] = 1.20
        return by_policy, {}, {"group": group}

    result = select_phase("R3", BASE, RULES, run)
    assert len(calls[0][1]) == 10
    assert calls[1][1] == calls[2][1] == {INCUMBENT, "hybrid_agg_max", "hybrid_agg_p90"}
    assert result["selected_policy"] == "hybrid_agg_p90"


def test_pi_uses_two_slots_and_must_beat_p_on_deeper_pairs():
    p, pi = "zone_p_only", "zone_pi_antiwindup"

    def run(_study, group, definitions):
        scores = {p: .8, pi: .7, "hybrid_agg_max": .75}
        if group != "D2":
            assert set(definitions) == {INCUMBENT, p, pi}
        if group == "D3":
            scores[pi] = .79
        return {
            name: {"building_1/weather": scores.get(name, 1.)} for name in definitions
        }, {}, {"group": group}

    report = select_phase("R3", BASE, RULES, run)
    assert report["d3"][pi]["gates"]["mean"]
    assert not report["d3"][pi]["ablation"]["pass"]
    assert not report["d3"][pi]["pass"]
    assert report["d4"][pi]["ablation"]["pass"]
    assert report["selected_policy"] == p


def test_pid_r3_keeps_a_fixed_p5_aggregation_comparator_within_two_slots():
    incumbent = {"family": "pid_water"}
    capacity_stop = {"status": "STOP", "reason": "uniform_vav_capacity_in_every_d2_ahu"}
    max_variant = "hybrid_agg_max"

    def run(_study, group, definitions):
        assert definitions[INCUMBENT] == incumbent and definitions[P5_MEAN] == BASE
        assert CAPACITY_WEIGHTED not in definitions
        if group == "D2":
            assert len(definitions) == 10
            assert definitions["zone_p_only"]["base"] == incumbent
            assert definitions["adaptive_damper"]["family"] == "pid_adaptive_damper"
        else:
            assert set(definitions) == {INCUMBENT, max_variant, P5_MEAN}
        scores = {INCUMBENT: 1.0, P5_MEAN: .9, max_variant: .75}
        return {name: {"building_1/weather": scores.get(name, 1.0)} for name in definitions}, {}, {"group": group}

    report = select_phase("R3", incumbent, RULES, run, p5_mean=BASE, capacity_evidence=capacity_stop)
    assert report["stopped_before_d2"][CAPACITY_WEIGHTED] == capacity_stop
    assert report["candidate_count_d2"] == 8
    assert report["d4"][max_variant]["ablation_reference"] == P5_MEAN
    assert report["selected_policy"] == max_variant


def test_r4_setback_requires_startup_p90_at_screen_and_deep_gate():
    setback = "offhours_setback"
    pair = "building_1/weather"
    for failed_group in ("D2", "D4"):
        def run(_study, group, definitions):
            scores = {name: {pair: .7 if name == setback else 1.0} for name in definitions}
            startup = {name: {pair: .12 if name == setback and group == failed_group else .1} for name in definitions}
            return scores, {"startup_per_scenario": startup, "episodes": cycling_rows(definitions, pair)}, {"group": group}

        report = select_phase("R4", BASE, RULES, run)
        assert report["selected_policy"] == INCUMBENT
        if failed_group == "D2":
            assert report["screen"]["comparisons"][setback]["incumbent"]["pass"]
            assert not report["screen"]["comparisons"][setback]["task_gates"]["startup_p90"]["pass"]
            assert report["finalist_count"] == 0
        else:
            assert report["d3"][setback]["pass"]
            assert report["d4"][setback]["gates"]["mean"] and not report["d4"][setback]["pass"]


def test_r4_skips_setback_already_present_in_the_locked_pid_base():
    r2 = {"family": "zone_pi_offhours", "config": {"eco_margin_k": .25}}
    r3 = {"family": "pid_zone_demand", "base": r2, "ki_per_step": .04}

    def run(_study, group, definitions):
        assert group == "D2" and "offhours_setback" not in definitions
        assert definitions["bounded_trend_rule"] == {"family": "pid_bounded_trend_rule", "base": r3}
        pair = "building_1/weather"
        return {name: {pair: 1.0} for name in definitions}, {"episodes": cycling_rows(definitions, pair)}, {"group": group}

    report = select_phase("R4", r3, RULES, run)
    assert report["selected_definition"] == r3
    assert report["stopped_before_d2"]["offhours_setback"]["status"] == "STOP"


def test_r4_trend_cannot_pass_d4_if_it_increases_ahu_reversals():
    pair, trend = "building_1/weather", "bounded_trend_rule"

    def run(_study, group, definitions):
        scores = {name: {pair: .7 if name == trend else 1.0} for name in definitions}
        startup = {name: {pair: .1} for name in definitions}
        counts = {INCUMBENT: 2, trend: 4 if group == "D4" else 2}
        return scores, {"startup_per_scenario": startup, "episodes": cycling_rows(definitions, pair, counts)}, {"group": group}

    report = select_phase("R4", BASE, RULES, run)
    assert report["d3"][trend]["pass"]
    assert not report["d4"][trend]["task_gates"]["ahu_short_reversals_p90"]["pass"]
    assert report["selected_policy"] == INCUMBENT


def test_r5_only_builds_a_joint_candidate_from_passed_components():
    called = []

    def run(name, group, definitions):
        called.append((name, definitions))
        values = {INCUMBENT: 1., SAT: .8, AIR: .85, HWS: .7, "joint_hvac_reset": .72}
        scores = {
            p: {f"building_{i}/weather": values[p] for i in range({"D2": 8, "D3": 30, "D4": 18}[group])}
            for p in definitions
        }
        startup = {p: dict.fromkeys(pairs, .12 if p == HWS else .10) for p, pairs in scores.items()}
        episodes = [{"policy_id": p, "scenario": pair, "diagnostics": {"reset_counts": dict.fromkeys((SAT, AIR, HWS), 1)}}
                    for p, pairs in scores.items() for pair in pairs]
        return scores, {"episodes": episodes, "startup_per_scenario": startup}, {"group": group}

    assert set(candidates_for("R5", BASE)) == {SAT, AIR, HWS}
    cold = {"groups": {group: {"pairs": ["building_0/weather"]} for group in ("D2", "D3", "D4")}}
    report = select_phase("R5", BASE, RULES, run, cold_cohorts=cold)
    assert set(called[1][1]) == {"joint_hvac_reset"}
    assert report["selected_definition"]["recipe"]["r5"] == [SAT, AIR]
    assert report["joint_interaction_by_pair"]["building_0/weather"] > 0
    assert not report["screen"]["comparisons"][HWS]["task_gates"]["startup_p90"]["pass"]
    assert candidates_for("R5", {"family": "pid_water"})[SAT]["components"] == [SAT]
