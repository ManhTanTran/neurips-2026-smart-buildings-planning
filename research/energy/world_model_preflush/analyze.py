"""Chấm cặp buổi sáng và chọn quy tắc ngưỡng theo tòa giữ lại."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import csv
from hashlib import file_digest
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
PUBLISHED = ROOT / "experiments/energy/world-model-preflush"
RATE_FIELDS = ("fan_w", "cooling_w", "pump_w", "gas_w")
SCORE_FIELDS = ("carbon_kg", "comfort", "energy", "carbon_score", "score")
STORE_FIELDS = ("tank_k", "envelope_kwh", "mass_kwh")
DEGREE_FIELDS = ("occupied_degree_people_k", "occupied_cold_degree_people_k",
                 "occupied_hot_degree_people_k")

# Ngưỡng lấy theo mốc vật lý hoặc độ rộng so với cổng v6, khóa trước kết quả.
RULE_GRIDS = {
    "oat_24h_k": (292.15, 294.15, 296.15, 298.15),
    "outside_advantage_k": (2.0, 4.0, 6.0, 8.0),
    "max_room_k": (295.65, 296.15, 296.65, 297.15),
    "warm_gap_k": (-0.5, 0.0, 0.25),
    "hours_to_open": (1.5, 2.5, 3.0),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as src:
        return file_digest(src, "sha256").hexdigest()


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def spread_arrays(arrays):
    low, high = arrays[0], arrays[0]
    for data in arrays[1:]:
        low, high = np.minimum(low, data), np.maximum(high, data)
    width = high - low
    return width if width.ndim == 1 else width.max(axis=1)


def mass_spread(filenames):
    with ExitStack() as stack:
        archives = [stack.enter_context(ZipFile(file)) for file in filenames]
        entries = [stack.enter_context(archive.open("mass_k.npy")) for archive in archives]
        specs = []
        for entry in entries:
            if np.lib.format.read_magic(entry) != (1, 0):
                raise ValueError("Phiên bản mảng nhiệt khối không có trong schema.")
            specs.append(np.lib.format.read_array_header_1_0(entry))
        (count, width), fortran, dtype = specs[0]
        if fortran or dtype != np.dtype("float32") or any(spec != specs[0] for spec in specs):
            raise ValueError("Trace giữa nhánh có grid khối nhiệt lệch schema.")
        # Mỗi nhánh giữ tối đa 8 MiB dữ liệu khối nhiệt một lúc.
        stride = max(1, 8 * 2**20 // (width * dtype.itemsize))
        spread = np.empty(count, dtype=np.float32)
        for lo in range(0, count, stride):
            hi = min(lo + stride, count)
            arrays = [np.frombuffer(entry.read((hi - lo) * width * dtype.itemsize), dtype=dtype)
                      .reshape((hi - lo, width)) for entry in entries]
            spread[lo:hi] = spread_arrays(arrays)
        return spread


def recovery(handles, files, timing, thresholds, steps):
    tank = spread_arrays([trace["tank_k"] for trace in handles.values()])
    rooms = spread_arrays([trace["zone_air_k"] for trace in handles.values()])
    mass = mass_spread(files)
    limits = ((tank, thresholds["tank_k"]), (rooms, thresholds["zone_max_k"]),
              (mass, thresholds["mass_max_k"]))
    stable = np.logical_and.reduce([data <= limit for data, limit in limits])
    streak = 0
    for index in range(timing["close"], timing["deadline"]):
        streak = streak + 1 if stable[index] else 0
        if index + 1 >= timing["recovery_earliest"] and streak >= steps:
            return index + 1, [float(data[index]) for data, _ in limits], True
    return timing["deadline"], [float(data[-1]) for data, _ in limits], False


def measures(trace, lo, hi, step):
    section = slice(lo, hi)
    occupied = trace["zone_occupancy"][section].sum(axis=1) > 0
    weighted_comfort = trace["comfort"][section]
    return {
        "steps": hi - lo, "occupied_steps": int(occupied.sum()),
        **{field.removesuffix("_w") + "_kwh": float(trace[field][section].sum() * step / 3.6e6)
           for field in RATE_FIELDS},
        **{field: float(trace[field][section].sum()) for field in SCORE_FIELDS},
        **{field + "h": float(trace[field][section].sum() * step / 3600) for field in DEGREE_FIELDS},
        "comfort_occupied": float(weighted_comfort[occupied].sum()),
        "comfort_occupied_per_step": float(weighted_comfort[occupied].mean()) if occupied.any() else 0.0,
    }


def collect_row(case, path, protocol, manifest_hash):
    pair = read_json(path / "pair.json")
    trace_hashes = pair["trace_sha256"]
    labels = sorted(trace_hashes)
    if pair["case"] != case or pair["provenance"]["manifest_sha256"] != manifest_hash:
        raise ValueError(f"Ca {case['id']} lệch manifest.")
    sidecars = {key: read_json(path / f"{key}.json") for key in labels}
    handles, files = {}, []
    try:
        for label in labels:
            file = path / f"{label}.npz"
            sidecar = sidecars[label]
            if (digest(file) != trace_hashes[label] or sidecar["sha256"] != trace_hashes[label]
                    or sidecar["identity"]["provenance"] != pair["provenance"]
                    or sidecar["identity"]["case"] != case):
                raise ValueError(f"Trace hoặc provenance sai checksum · {case['id']}/{label}.")
            files.append(file)
            handles[label] = np.load(file, allow_pickle=False)

        timing = sidecars["off"]
        change = pair["checks"]["on"]["changed_in_window"]
        decision = pair["decision"]
        if bool(change) != bool(decision):
            raise ValueError(f"Cờ can thiệp và lệnh thực không nhất quán · {case['id']}.")
        start = decision["step"] if decision else timing["begin"]
        end, spread, recovered = recovery(handles, files, timing, protocol["thresholds"],
                                          protocol["windows"]["stable_steps"])
        active = {arm: np.any(trace["preflush_ahu"], axis=1) for arm, trace in handles.items()}
        if active["off"][timing["begin"]:timing["opening"]].any() or (decision and not active["on"][start]):
            raise ValueError(f"Chốt can thiệp sai ở ca {case['id']}.")
        arm_results = {}
        for arm, trace in handles.items():
            step = protocol["step_seconds"]
            arm_results[arm] = dict(
                total=measures(trace, start, end, step),
                dawn=dict(measures(trace, start, timing["opening"], step),
                          preflush_steps=int(active[arm][start:timing["opening"]].sum())),
                shift=measures(trace, timing["opening"], timing["close"], step),
                recovery=measures(trace, timing["close"], end, step),
                at_deadline=measures(trace, start, timing["deadline"], step),
                store_at_end={field: float(trace[field][end - 1]) for field in STORE_FIELDS},
                store_at_deadline={field: float(trace[field][-1]) for field in STORE_FIELDS},
            )
            for endpoint in ("store_at_end", "store_at_deadline"):
                state = arm_results[arm][endpoint]
                state["tank_kwh_above_0c"] = (state["tank_k"] - 273.15) * timing["tank_j_per_k"] / 3.6e6
        timestamp = str(np.datetime64(int(handles["off"]["timestamp_s"][end]), "s"))
        sv = arm_results[pair["v6_arm"]]["total"]["score"]
        on, off = (arm_results[key]["total"] for key in ("on", "off"))
        delta = on["score"] - off["score"]
        tie = protocol["thresholds"]["near_tie_score_total"]
        status = "khong_doi_lenh" if not change else ("loi" if delta < -tie else "hai" if delta > tie else "gan_hoa")
        comfort_tol = protocol["thresholds"]["comfort_gate_score_per_occupied_step"]
        comfort_v6 = arm_results[pair["v6_arm"]]["total"]["comfort_occupied_per_step"]
        safe_scores = [m["total"]["score"] for m in arm_results.values()
                       if m["total"]["comfort_occupied_per_step"] <= comfort_v6 + comfort_tol]
        deadline = {arm: values["at_deadline"]["score"] for arm, values in arm_results.items()}
        return dict(id=case["id"], name=case["name"], building=case["building"], split=case["split"],
                    morning=case["morning"], climate=case["climate"],
                    stratum_priority=case["stratum_priority"], stratum=decision["kind"] if decision else None,
                    decision=decision, provenance=pair["provenance"], trace_sha256=trace_hashes,
                    checks=pair["checks"], v6_arm=pair["v6_arm"], changed_steps=change,
                    recovered=recovered, end=timestamp, end_step=end, deadline=timing["deadline"],
                    tank_spread_k=spread[0], zone_spread_k=spread[1], mass_spread_k=spread[2],
                    score_winner=status, score_delta_on_minus_off=delta,
                    score_delta_on_minus_off_at_deadline=deadline["on"] - deadline["off"],
                    oracle_gain=max(0., sv - min(on["score"], off["score"])),
                    oracle_gain_comfort=max(0., sv - min(safe_scores)),
                    oracle_gain_at_deadline=max(0., deadline[pair["v6_arm"]] - min(deadline["on"], deadline["off"])),
                    v6_score=sv, v6_score_at_deadline=deadline[pair["v6_arm"]], arms=arm_results)
    finally:
        for handle in handles.values():
            handle.close()


def aggregate_by_building(rows, metric):
    groups = defaultdict(list)
    for row in rows:
        groups[row["building"]].append(row[metric])
    return {building: float(np.mean(values)) for building, values in sorted(groups.items())}


def estimate(rows, metric, bootstrap):
    groups = aggregate_by_building(rows, metric)
    if not groups:
        return dict(mean=None, building_means={}, ci95=None)
    values = np.array(list(groups.values()))
    ci = None
    if len(values) >= 2:
        rng = np.random.default_rng(bootstrap["seed"])
        samples = rng.choice(values, size=(bootstrap["iterations"], len(values)), replace=True)
        ci = [float(x) for x in np.quantile(samples.mean(axis=1), [0.025, 0.975])]
    return dict(mean=float(values.mean()), building_means=groups, ci95=ci)


def make_rule(field, condition, threshold, arm):
    return dict(field=field, condition=condition, threshold=threshold, arm=arm)


def predicts(row, rule):
    if rule is None:
        return row["v6_arm"]
    value = row["decision"]["features"][rule["field"]]
    threshold = rule["threshold"]
    passes = value >= threshold if rule["condition"] == ">=" else value <= threshold
    return rule["arm"] if passes else row["v6_arm"]


def evaluate_rule(rows, rule, thresholds, bootstrap):
    outcomes = []
    violations = []
    for row in rows:
        arm = predicts(row, rule)
        chosen = row["arms"][arm]["total"]
        original = row["arms"][row["v6_arm"]]["total"]
        if chosen["comfort_occupied_per_step"] > (
                original["comfort_occupied_per_step"] + thresholds["comfort_gate_score_per_occupied_step"]):
            violations.append(row["id"])
        outcomes.append(dict(id=row["id"], building=row["building"], selected_arm=arm,
                             changed_from_v6=arm != row["v6_arm"], gain=row["v6_score"] - chosen["score"]))
    return dict(outcomes=outcomes, violations=violations, changed=sum(x["changed_from_v6"] for x in outcomes),
                gain=estimate(outcomes, "gain", bootstrap))


def select_rule(train, validation, protocol, finished):
    sig = {"loi", "hai"}
    if (not finished or len(train) < 4 or len({r["building"] for r in train}) < 3
            or {r["score_winner"] for r in train} & sig != sig):
        return dict(status="Train chưa đủ cặp, tòa hoặc hai dấu lợi/hại để chọn ngưỡng.")
    params = protocol["thresholds"], protocol["analysis"]["bootstrap"]
    best_rule = None
    best_train = evaluate_rule(train, None, *params)
    for field, thresholds in RULE_GRIDS.items():
        for threshold in thresholds:
            for condition in (">=", "<="):
                for arm in ("on", "off"):
                    rule = make_rule(field, condition, threshold, arm)
                    result = evaluate_rule(train, rule, *params)
                    if not result["violations"] and result["gain"]["mean"] > best_train["gain"]["mean"] + 1e-12:
                        best_rule, best_train = rule, result
    if best_rule is None:
        return dict(status="Không có ngưỡng thắng v6 trên train với chốt tiện nghi.",
                    rule=best_rule, train=best_train)
    if len(validation) < 3 or len({r["building"] for r in validation}) < 2:
        return dict(status="Đã chọn trên train. Validation chưa đủ cặp hoặc tòa.",
                    rule=best_rule, train=best_train)
    return dict(status="Đã kiểm tra quy tắc đã chọn trên các tòa giữ lại.", rule=best_rule,
                train=best_train, validation=evaluate_rule(validation, best_rule, *params))


def summarize_group(group, protocol):
    bootstrap = protocol["analysis"]["bootstrap"]
    changed = [row for row in group if row["changed_steps"] and not row["duplicate"]]
    usable = [row for row in changed if row["recovered"]]
    return dict(
        count=len(group), building_count=len({row["building"] for row in group}),
        climate_counts=dict(Counter(row["climate"] for row in group)),
        usable=len(usable), usable_buildings=sorted({row["building"] for row in usable}),
        usable_climates=dict(Counter(row["climate"] for row in usable)),
        usable_strata=dict(Counter(row["stratum"] for row in usable)),
        changed=len(changed), no_action_change=sum(not row["changed_steps"] for row in group),
        duplicates=sum(row["duplicate"] for row in group),
        censored=[row["id"] for row in changed if not row["recovered"]],
        recovered_changed_outcomes=dict(Counter(row["score_winner"] for row in usable)),
        outcomes_at_deadline=dict(Counter(
            "loi" if val < -protocol["thresholds"]["near_tie_score_total"] else
            "hai" if val > protocol["thresholds"]["near_tie_score_total"] else "gan_hoa"
            for val in (row["score_delta_on_minus_off_at_deadline"] for row in changed))),
        metrics=dict(
            delta=estimate(usable, "score_delta_on_minus_off", bootstrap),
            delta_at_deadline=estimate(changed, "score_delta_on_minus_off_at_deadline", bootstrap),
            oracle_gain=estimate(usable, "oracle_gain", bootstrap),
            oracle_gain_comfort=estimate(usable, "oracle_gain_comfort", bootstrap),
            oracle_gain_at_deadline=estimate(changed, "oracle_gain_at_deadline", bootstrap),
            v6_score=estimate(usable, "v6_score", bootstrap),
            v6_score_at_deadline=estimate(changed, "v6_score_at_deadline", bootstrap)),
    )


def flatten(row):
    features = row["decision"]["features"] if row["decision"] else {}
    flat = {key: value for key, value in row.items() if not isinstance(value, dict)}
    if row["decision"]:
        flat["decision_at"] = row["decision"]["stamp"]
    flat.pop("decision", None)
    flat.update(features)
    for arm, arm_result in row["arms"].items():
        for window, metrics in arm_result.items():
            flat.update({f"{arm}_{window}_{key}": value for key, value in metrics.items()})
    for phase in ("total", "dawn", "shift", "recovery", "at_deadline", "store_at_end", "store_at_deadline"):
        for key, value in row["arms"]["on"][phase].items():
            flat[f"delta_{phase}_{key}"] = value - row["arms"]["off"][phase][key]
    return flat


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--traces", type=Path, required=True, help="Thư mục trace đã thu")
    parser.add_argument("--output", type=Path, default=PUBLISHED, help="Nơi lưu bảng và thống kê")
    parser.add_argument("--manifest", type=Path, default=PUBLISHED / "manifest.json",
                        help="Manifest của đợt chính hoặc đợt bổ sung")
    parser.add_argument("--screening", type=Path, help="Danh sách ca đã chốt từ bước sàng lọc bổ sung")
    parser.add_argument("--partial", action="store_true", help="Chỉ mô tả các ca đã chốt, chưa chọn quy tắc")
    args = parser.parse_args()
    manifest = args.manifest
    manifest_hash = digest(manifest)
    if manifest_hash != manifest.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("Manifest lệch checksum.")
    protocol = read_json(manifest)
    cases = protocol["cases"]
    supplemental = args.screening is not None
    if supplemental:
        selection = read_json(args.screening)
        if selection["manifest_sha256"] != manifest_hash:
            raise ValueError("Danh sách bổ sung lệch manifest.")
        cases = [case for case in cases if case["id"] in selection["selected"]]
        if [case["id"] for case in cases] != selection["selected"]:
            raise ValueError("Có ID ngoài thứ tự hoặc nằm ngoài manifest bổ sung.")
    seen = set()
    rows, missing = [], []
    for case in cases:
        folder = args.traces / case["id"]
        if not (folder / "pair.json").exists():
            missing.append(case["id"])
            continue
        row = collect_row(case, folder, protocol, manifest_hash)
        if supplemental and row["provenance"]["screening_sha256"] != digest(args.screening):
            raise ValueError("Trace bổ sung lệch danh sách sàng lọc đã chốt.")
        key = case["building"], case["morning"]
        row["duplicate"] = key in seen
        seen.add(key)
        rows.append(row)
    if not rows or (missing and not args.partial):
        raise ValueError(f"Chưa đủ cặp đã chốt · {', '.join(missing)}.")
    usable = [row for row in rows if row["changed_steps"] and row["recovered"] and not row["duplicate"]]
    stats = {name: summarize_group([row for row in rows if name == "all" or row["split"] == name], protocol)
             for name in ("all", "train", "validation")}
    train = [row for row in usable if row["split"] == "train"]
    validation = [row for row in usable if row["split"] == "validation"]
    rule = (dict(status="Đợt bổ sung dành cho mô tả các ca sát cổng ấm.") if supplemental
            else select_rule(train, validation, protocol, not missing))
    by_climate = {climate: summarize_group([row for row in rows if row["climate"] == climate], protocol)
                  for climate in sorted({row["climate"] for row in rows})}
    args.output.mkdir(parents=True, exist_ok=True)
    data = list(map(flatten, rows))
    fields = [(key for key in line) for line in data]
    fieldnames = list(dict.fromkeys(key for keys in fields for key in keys))
    with (args.output / "pairs.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    write_json(args.output / "trace-index.json", [{key: row[key] for key in
               ("id", "name", "morning", "decision", "trace_sha256", "checks", "provenance")} for row in rows])
    write_json(args.output / "summary.json", dict(manifest_sha256=manifest_hash, missing=missing,
                                                  stats=stats, by_climate=by_climate, rule=rule))
    print(f"Đã chấm {len(rows)}/{len(cases)} buổi · {len(usable)} cặp đổi lệnh đã hồi phục.")
    print(rule["status"])


if __name__ == "__main__":
    main()
