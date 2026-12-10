"""Xuất bảng và trace gọn cho Chat 2 từ các checkpoint đã xác minh."""

import argparse
from collections import defaultdict
import csv
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

from research.energy.v6_preflush_duration import DATA, gate_buildings, load_design
from research.energy.world_model_preflush import run


def write_csv(path, rows):
    if not rows:
        return
    names = list(dict.fromkeys(field for row in rows for field in row))
    with path.open("w", newline="", encoding="utf-8") as sink:
        writer = csv.DictWriter(sink, fieldnames=names, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def audit_tables(audit, seconds):
    per_ahu, per_case, events = [], [], []
    for entry in audit:
        ident = entry["case"]
        case_fields = {key: entry[key] for key in ("case", "building", "climate", "morning", "eligible_gate")}
        by_ahu = defaultdict(list)
        for event in entry["events"]:
            by_ahu[event["ahu"]].append(event)
            events.append(dict(case=ident, **event))
        current = []
        for ahu, rows in by_ahu.items():
            loaded = sum(row["loaded"] for row in rows)
            row = dict(
                **case_fields, ahu=ahu, preflush_steps=sum(row["preflush"] for row in rows),
                loaded_preflush_steps=loaded, loaded_preflush_minutes=loaded * seconds / 60,
                preflush_fan_kwh=sum(row["fan_w"] for row in rows if row["preflush"]) * seconds / 3.6e6,
                tail_steps=sum(row["tail"] for row in rows),
                loaded_tail_steps=sum(row["tail"] and row["loaded"] for row in rows),
                tail_fan_kwh=sum(row["fan_w"] for row in rows if row["tail"]) * seconds / 3.6e6,
                loaded_run_cut_steps=sum(row["loaded_cut"] for row in rows),
                cut_baseline_fan_kwh=sum(row["fan_w"] for row in rows if row["loaded_cut"]) * seconds / 3.6e6,
            )
            current.append(row)
        per_ahu.extend(current)
        loaded_steps = len({row["step"] for row in entry["events"] if row["loaded"]})
        per_case.append(dict(
            **case_fields, ahu_count=len(current), loaded_preflush_steps_any_ahu=loaded_steps,
            loaded_preflush_minutes_any_ahu=loaded_steps * seconds / 60,
            loaded_cut_steps_any_ahu=len({row["step"] for row in entry["events"] if row["loaded_cut"]}),
            tail_fan_kwh=sum(row["tail_fan_kwh"] for row in current),
            loaded_run_cut_ahu_steps=sum(row["loaded_run_cut_steps"] for row in current),
            cut_baseline_fan_kwh=sum(row["cut_baseline_fan_kwh"] for row in current),
            command_parity_steps=entry["parity_command_steps"], simulator_parity_steps=entry["parity_sim_steps"],
            source_trace_sha256=entry["case_source_sha256"], action_sha256=entry["action_sha256"],
        ))
    return per_ahu, per_case, events


def compact_trace(raw, output):
    with (np.load(raw, allow_pickle=False) as trace,
          ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive):
        for field in trace.files:
            if field in ("observation", "mass_k"):
                continue
            with archive.open(field + ".npy", "w") as entry:
                np.lib.format.write_array(entry, trace[field], allow_pickle=False)
    return run.digest(output)


def audit_buildings(per_case):
    groups = defaultdict(list)
    for row in per_case:
        if row["eligible_gate"]:
            groups[row["building"]].append(row)
    return [
        dict(building=building, mornings=len(rows),
             mornings_with_loaded_cut=sum(row["loaded_cut_steps_any_ahu"] > 0 for row in rows),
             loaded_preflush_minutes_any_ahu=sum(row["loaded_preflush_minutes_any_ahu"] for row in rows),
             loaded_cut_morning_steps=sum(row["loaded_cut_steps_any_ahu"] for row in rows),
             loaded_cut_ahu_steps=sum(row["loaded_run_cut_ahu_steps"] for row in rows),
             tail_fan_kwh=sum(row["tail_fan_kwh"] for row in rows))
        for building, rows in sorted(groups.items())
    ]


def export_pairs(local, output, design):
    pair_rows, metadata, stats, index = [], [], [], []
    for case in design["cases"]:
        if case["split"] != "train" or case["building"] not in design["split"]["train"]:
            continue
        folder = local / case["id"]
        result = run.read_json(folder / "pair.json")
        ident = result["id"]
        compact = {}
        for arm in ("full", "short"):
            path = folder / f"{arm}.npz"
            sidecar = run.read_json(folder / f"{arm}.json")
            if (sidecar["identity"]["case"] != case or sidecar["identity"]["label"] != arm
                    or sidecar["identity"]["provenance"] != result["provenance"]
                    or sidecar["sha256"] != result["trace_sha256"][arm] or run.digest(path) != sidecar["sha256"]):
                raise ValueError(f"Trace gốc hoặc sidecar lệch SHA-256 · {ident}/{arm}.")
            name = f"{ident}-{arm}.npz"
            compact[arm] = dict(file=name, sha256=compact_trace(path, output / name), sidecar=sidecar,
                                raw_sha256=result["trace_sha256"][arm])
        index.append(dict(id=ident, full=compact["full"], short=compact["short"],
                          prefix_sha256=result["prefix_sha256"]))
        scalars = {k: v for k, v in result.items()
                   if k not in ("arms", "decision", "branch", "delta", "trace_sha256", "ahus", "provenance")}
        features = result["decision"]["features"] if result["decision"] else {}
        pair_rows.append(dict(
            **scalars, decision_step=result["decision"]["step"] if result["decision"] else None,
            **{f"feature_{key}": val for key, val in features.items()},
            **{f"delta_{window}_{key}": value for window, delta in result["delta"].items()
               for key, value in delta.items()},
        ))
        stats.extend(dict(id=ident, building=case["building"], **ahu) for ahu in result["ahus"])
        metadata.append(result)
    write_csv(output / "pairs.csv", pair_rows)
    write_csv(output / "pairs-ahu.csv", stats)
    run.save_json(output / "pairs.json", metadata)
    run.save_json(output / "trace-index.json", index)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", required=True, type=Path, help="Thư mục checkpoint của runner.")
    parser.add_argument("--output", default=DATA, type=Path, help="Thư mục bàn giao kết quả.")
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    design, manifest_hash = load_design()
    audit = []
    for ident in design["audit"]:
        path = args.local / f"audit-{ident}.json"
        if path.exists():
            entry = run.read_json(path)
            if entry["provenance"]["manifest_sha256"] != manifest_hash or entry["case"] != ident:
                raise ValueError(f"Audit {ident} lệch manifest.")
            audit.append(entry)
    buildings = gate_buildings(audit)
    per_ahu, per_case, events = audit_tables(audit, design["step_seconds"])
    write_csv(output / "audit-ahu.csv", per_ahu)
    write_csv(output / "audit-mornings.csv", per_case)
    write_csv(output / "audit-buildings.csv", audit_buildings(per_case))
    write_csv(output / "audit-events.csv", events)
    failure_path = args.local / "failure-audit.json"
    failure = run.read_json(failure_path) if failure_path.exists() else None
    passed = not failure and len(audit) == len(design["audit"]) and len(buildings) >= 2
    run.save_json(output / "audit-status.json", dict(
        manifest_sha256=manifest_hash, passed=passed, train_buildings=buildings,
        complete=len(audit), expected=len(design["audit"]), failure=failure,
        simulator_provenance=audit[0]["provenance"] if audit else None))
    if passed:
        export_pairs(args.local, output, design)
    selected = sorted(path for path in output.iterdir()
                      if path.suffix in (".csv", ".json", ".npz"))
    (output / "artifacts.sha256").write_text(
        "".join(f"{run.digest(path)}  {path.name}\n" for path in selected),
        encoding="ascii", newline="\n")
    print(f"Audit {len(audit)}/{len(design['audit'])} · tòa qua gate {buildings} · {len(selected)} tệp",
          flush=True)


if __name__ == "__main__":
    main()
