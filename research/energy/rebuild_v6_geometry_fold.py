from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json

import numpy as np
from threadpoolctl import threadpool_limits

from research.features.geometry import FEATURE_NAMES
from research.model.collect_thermal_data import DEFAULT_EPISODES, _collect_episode_worker, fit_building_zones
from research.model.train_geometry_prior import TARGETS, _fit_full_model_spec

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "rebuild"
HELD_OUT = "building_train_8"

def collect(task):
    with threadpool_limits(1):
        result = _collect_episode_worker(task)
    print(f"Đã thu {result['building']}/{result['scenario']} · {result['n_trans']} chuyển tiếp.", flush=True)
    return result

def main():
    episodes = [(b, s) for b, s in DEFAULT_EPISODES if b != HELD_OUT]
    OUT.mkdir(exist_ok=True)
    trans = OUT / "transitions"
    trans.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=3) as pool:
        diagnostics = list(pool.map(collect, [(b, s, 576, 72001, str(trans)) for b, s in episodes]))
    if any(run["guarded_steps"] or run["n_trans"] != 576 for run in diagnostics):
        raise ValueError("Lượt tạo prior thiếu bước hoặc dùng lệnh dự phòng.")
    records = []
    for building in sorted({b for b, _ in episodes}):
        paths = [trans / f"{b}__{s}.npz" for b, s in episodes if b == building]
        records.extend(fit_building_zones(building, paths))
    names = list(FEATURE_NAMES)
    groups = np.array([r["building"] for r in records])
    matrix = np.array([[r["features"][name] for name in names] for r in records])
    targets = {key: np.array([np.nan if r["targets"][key] is None else r["targets"][key] for r in records])
               for key in TARGETS}
    spec = _fit_full_model_spec("ridge", matrix, groups, targets, names, held_out=HELD_OUT)
    spec["training_buildings"] = sorted(set(groups.tolist()))
    payloads = {"fold_building_train_8.json": spec,
                "training_receipt.json": {"buildings": spec["training_buildings"], "zones": len(records),
                                          "episodes": diagnostics}}
    for name, payload in payloads.items():
        (OUT / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                                encoding="utf-8", newline="\n")
    print(f"Đã khóa prior giữ lại {HELD_OUT} · {len(records)} phòng huấn luyện.", flush=True)

if __name__ == "__main__":
    with threadpool_limits(1):
        main()
