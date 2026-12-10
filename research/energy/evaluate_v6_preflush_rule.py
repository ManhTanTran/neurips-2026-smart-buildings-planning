"""Chấm hai chính sách preflush trên năm cặp train đã khóa ở Chat 1."""

import argparse
from collections import Counter, defaultdict
from hashlib import file_digest
from itertools import product
import json
from math import isclose
from pathlib import Path
from statistics import mean


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "experiments/energy/v6-preflush-duration"
SOURCE_COMMIT = "9634a12c1775b5a5a66e39f56520e8ad5ba410d0"
CHECKSUM_LIST_SHA256 = "010d50f87d819d3f8670302cc52a420680f3d722d20907dc02ef36d9763e299d"
WINDOWS = ("total", "dawn", "shift", "recovery", "deadline")
METRICS = (
    "score", "comfort", "comfort_occupied", "occupied_degree_people_kh", "energy",
    "carbon_score", "fan_kwh", "cooling_kwh", "pump_kwh", "gas_kwh", "carbon_kg",
)


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def load_train_pairs():
    checksums = DATA / "artifacts.sha256"
    if sha256(checksums) != CHECKSUM_LIST_SHA256:
        raise ValueError("Danh sách checksum khác commit Chat 1.")
    files = {}
    for line in checksums.read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ", 1)
        if sha256(DATA / name) != digest:
            raise ValueError(f"Không khớp SHA-256 · {name}.")
        files[name] = digest

    manifest = read_json(DATA / "manifest.json")
    train = set(manifest["split"]["train"])
    cases = {case["id"]: (case["building"], case["morning"]) for case in manifest["cases"]
             if case["split"] == "train" and case["building"] in train}
    rows = read_json(DATA / "pairs.json")
    observed = [(row["building"], row["morning"]) for row in rows]
    if (len(rows) != 5 or len(set(observed)) != len(rows)
            or {row["id"]: identity for row, identity in zip(rows, observed)} != cases
            or set(manifest["split"]["validation"]) & train):
        raise ValueError("Bảng điểm khác năm buổi train đã khóa.")
    if manifest["treatment"]["cap_steps_per_ahu"] != 31:
        raise ValueError("Trần trong manifest khác 31 bước.")

    index = {entry["id"]: entry for entry in read_json(DATA / "trace-index.json")}
    for row in rows:
        ident = row["id"]
        entry = index[ident]
        if row["provenance"]["manifest_sha256"] != files["manifest.json"]:
            raise ValueError(f"Nhãn lệch manifest · {ident}.")
        for arm in ("full", "short"):
            trace = entry[arm]
            if (trace["raw_sha256"] != row["trace_sha256"][arm]
                    or trace["sha256"] != files[trace["file"]]):
                raise ValueError(f"Trace lệch nhãn · {ident}/{arm}.")
        one_path = row["first_changed_step"] is None
        if one_path:
            if (entry["short"]["sha256"] != entry["full"]["sha256"]
                    or row["arms"]["short"] != row["arms"]["full"]
                    or row["label_short_minus_full"] is not None):
                raise ValueError(f"Hai nhánh của ca không đổi lệnh phải trùng nhau · {ident}.")
        elif not row["recovered"]:
            raise ValueError(f"Phải tách riêng ca đổi lệnh bị kiểm duyệt · {ident}.")
        elif not isclose(row["label_short_minus_full"],
                         row["arms"]["short"]["total"]["score"] - row["arms"]["full"]["total"]["score"],
                         rel_tol=0, abs_tol=1e-12):
            raise ValueError(f"Điểm tính lại lệch nhãn · {ident}.")
    return manifest, rows, files


def summarize(rows, window):
    policies = {}
    for label in ("full", "short"):
        values = [row["arms"][label][window] for row in rows]
        result = {key: sum(arm[key] for arm in values) for key in METRICS}
        result["occupied_steps"] = sum(arm["occupied_steps"] for arm in values)
        result["comfort_occupied_per_step"] = (
            result["comfort_occupied"] / result["occupied_steps"] if result["occupied_steps"] else 0.0
        )
        policies[label] = result
    full, short = policies["full"], policies["short"]
    return dict(**policies, delta_short_minus_full={key: short[key] - full[key] for key in full})


def percentile(sorted_values, probability):
    index = probability * (len(sorted_values) - 1)
    lower = int(index)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (index - lower) * (sorted_values[upper] - sorted_values[lower])


def cluster_uncertainty(estimates):
    values = list(estimates.values())
    draws = sorted(map(mean, product(values, repeat=len(values))))
    return dict(
        per_building_mean=estimates, buildings=len(values), balance_mean=mean(values),
        bootstrap_draws=len(draws), bootstrap_percentiles_95=[percentile(draws, p) for p in (0.025, 0.975)],
        leave_one_building_out={building: mean(v for key, v in estimates.items() if key != building)
                                for building in estimates},
    )


def evaluate(manifest, rows, files):
    by_building = defaultdict(list)
    for row in rows:
        by_building[row["building"]].append(row)

    tie = manifest["thresholds"]["near_tie_score_total"]
    gate = manifest["thresholds"]["comfort_gate_score_per_occupied_step"]
    details = []
    for row in rows:
        delta = summarize([row], "total")["delta_short_minus_full"]
        score = delta["score"]
        violation = delta["comfort_occupied_per_step"] > gate
        if violation != row["comfort_violation"]:
            raise ValueError(f"Cờ tiện nghi lệch nhãn · {row['id']}.")
        details.append(dict(
            id=row["id"], building=row["building"], status=row["status"],
            changed=row["first_changed_step"] is not None, recovered=row["recovered"],
            delta_score=score, delta_score_at_deadline=summarize([row], "deadline")["delta_short_minus_full"]["score"],
            practical_tie=abs(score) <= tie, delta_comfort_per_occupied_step=delta["comfort_occupied_per_step"],
            comfort_violation=violation,
        ))

    windows = {window: summarize(rows, window) for window in WINDOWS}
    total = windows["total"]
    building_windows = {building: dict(mornings=len(group),
                                       windows={window: summarize(group, window) for window in WINDOWS})
                        for building, group in sorted(by_building.items())}
    score_uncertainty = {}
    for window in ("total", "deadline"):
        score_uncertainty[window] = cluster_uncertainty({
            building: values["windows"][window]["delta_short_minus_full"]["score"] / values["mornings"]
            for building, values in building_windows.items()
        })
    comfort_uncertainty = cluster_uncertainty({
        building: values["windows"]["total"]["delta_short_minus_full"]["comfort_occupied_per_step"]
        for building, values in building_windows.items()
    })
    return dict(
        source_commit=SOURCE_COMMIT, source_manifest_sha256=files["manifest.json"], source_pairs_sha256=files["pairs.json"],
        cap_steps_per_ahu=31, train_buildings=sorted(by_building), held_out_buildings=manifest["split"]["validation"],
        mornings=len(rows), primary_windows="Ca đổi lệnh dùng cửa sổ tới hồi phục chung. Ca trùng quỹ đạo dùng tới hạn.",
        thresholds=dict(near_tie=tie, comfort_per_occupied_step=gate),
        score_increase_percent=100 * total["delta_short_minus_full"]["score"] / total["full"]["score"],
        raw_score_signs=dict(Counter("positive" if item["delta_score"] > 0 else
                                    "negative" if item["delta_score"] < 0 else "zero" for item in details)),
        near_ties_among_changed=sum(item["changed"] and item["practical_tie"] for item in details),
        oracle_gain=sum(max(0.0, -item["delta_score"]) for item in details),
        oracle_gain_comfort=sum(max(0.0, -item["delta_score"]) for item in details if not item["comfort_violation"]),
        per_morning=details, windows=windows,
        by_building=building_windows, score_uncertainty=score_uncertainty, comfort_uncertainty=comfort_uncertainty,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Tệp JSON kết quả.")
    args = parser.parse_args()
    result = evaluate(*load_train_pairs())
    payload = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    if args.output is None:
        print(payload, end="")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8", newline="\n")
        print(f"Đã chấm {result['mornings']} buổi train · {args.output}")


if __name__ == "__main__":
    main()
