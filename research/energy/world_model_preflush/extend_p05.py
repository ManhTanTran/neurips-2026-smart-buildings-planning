"""Nối dài cặp p05 qua hạn gốc, replay từ reset và giữ trace tách riêng."""
from contextlib import chdir
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from threadpoolctl import threadpool_limits

from research.energy.world_model_preflush import run
from research.energy.world_model_preflush.analyze import recovery
from research.energy.preflush_coil_policy import ROOT
from research.energy.run_coil_hot_water_pilot import notebook_policy

starter = (ROOT / "starter-kit").resolve()
manifest, manifest_hash = run.load_protocol()
protocol = dict(manifest)
protocol["budget"] = dict(manifest["budget"], max_steps_per_arm=1500)
case = next(c for c in manifest["cases"] if c["id"] == "p05")
folder = ROOT / "experiments/energy/world-model-preflush/extension-p05"
folder.mkdir(parents=True, exist_ok=True)
original = ROOT / "experiments/energy/world-model-preflush/traces-v2/p05"
locked_decision = json.loads((original / "decision.json").read_text(encoding="utf8"))["decision"]
policy = run.policy_with_switch(notebook_policy(ROOT / manifest["v6"]["notebook"]))
results = {}
run.reduce_priority()
with threadpool_limits(limits=1), chdir(starter):
    for label in ("off", "on"):
        if run.available_ram_mib() < manifest["budget"]["minimum_available_ram_mib"]:
            raise MemoryError("RAM thấp hơn ngưỡng manifest; giữ nguyên trace hiện có.")
        trace, meta = run.simulate(starter, case, protocol, label, policy,
                                   None if label == "off" else locked_decision, max_steps=1500)
        target = folder / f"{label}.npz"
        tmp = target.with_suffix(".tmp")
        with ZipFile(tmp, "w", compression=ZIP_DEFLATED, compresslevel=1) as archive:
            for key, values in trace.items():
                with archive.open(f"{key}.npy", "w", force_zip64=True) as member:
                    np.lib.format.write_array(member, values, allow_pickle=False)
        tmp.replace(target)
        results[label] = meta
        print(f"Đã replay p05/{label} tới {meta['deadline']} bước", flush=True)

# Buộc khớp từng mảng prefix 780 bước trước khi dùng phần nối dài.
for label in ("off", "on"):
    with np.load(original / f"{label}.npz", allow_pickle=False) as old, np.load(folder / f"{label}.npz", allow_pickle=False) as new:
        for key in old.files:
            n = 781 if key in ("observation", "timestamp_s") else 780
            if not np.array_equal(old[key][:n], new[key][:n]):
                raise ValueError(f"Prefix p05/{label}/{key} lệch trace gốc")
print("Prefix ON/OFF khớp từng phần tử đến hết hạn gốc.", flush=True)

with np.load(folder / "off.npz", allow_pickle=False) as off, np.load(folder / "on.npz", allow_pickle=False) as on:
    arrays = {"off": off, "on": on}
    files = [folder / "off.npz", folder / "on.npz"]
    end, spread, recovered = recovery(arrays, files, results["off"], manifest["thresholds"],
                                      manifest["windows"]["stable_steps"])
    start = locked_decision["step"]
    metrics = {}
    for label, trace in arrays.items():
        metrics[label] = {
            "score_to_recovery": float(trace["score"][start:end].sum()),
            "score_at_old_deadline": float(trace["score"][start:780].sum()),
            "score_to_extended_end": float(trace["score"][start:end].sum()),
            "comfort_occupied_to_recovery": float(trace["comfort"][start:end].sum()),
            "comfort_occupied_steps": int((trace["zone_occupancy"][start:end].sum(axis=1) > 0).sum()),
            "tank_end_k": float(trace["tank_k"][end-1]),
            "room_mean_end_k": float(trace["zone_air_k"][end-1].mean()),
            "mass_mean_end_k": float(trace["mass_k"][end-1].mean()),
        }
    result = {"case":"p05", "kind":"posthoc_extension", "selection_note":"Selected after seeing original deadline outcome; supplemental only.",
              "original_deadline_step":780,"extended_steps":end - 780,"max_simulated_step":1500,"decision_step":start,
              "recovered":recovered,"recovery_step":end,"spread_k":{"tank":spread[0],"rooms":spread[1],"mass":spread[2]},
              "delta_on_minus_off_at_original_deadline":metrics["on"]["score_at_old_deadline"]-metrics["off"]["score_at_old_deadline"],
              "delta_on_minus_off_to_recovery":metrics["on"]["score_to_recovery"]-metrics["off"]["score_to_recovery"],
              "metrics":metrics,"runner_sha256":run.digest(ROOT / "research/energy/world_model_preflush/run.py"),"trace_sha256":{label:run.digest(folder/f"{label}.npz") for label in ("off","on")},
              "matched_prefix_steps":780,"prefix_arrays_equal":True,
              "original_trace_sha256":{label:run.digest(original/f"{label}.npz") for label in ("off","on")}}
(folder / "result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
