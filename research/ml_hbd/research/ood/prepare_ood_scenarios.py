"""Generate, normalize, and verify the locked 8-scenario Phase 6 OOD Holdout Suite.

Maintains both:
1. Competition-scale OOD evaluation suite (`experiments/ood_scenarios/eval_suite/`)
   using 4 unseen composite OOD buildings (seeds >= 500 matching shipped building
   footprint scales so full 30-day 8,640-step episodes run quickly) paired with
   the 8 locked OOD weather strips (`minneapolis_1/4/7` + 5 unused strips).
2. Mega-scale OOD profiling suite (`experiments/ood_scenarios/`, default
   `run_floor_generator` ranges, up to 120 zones) when `--mega` is passed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from typing import Any

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.features.geometry import extract_building_geometry
from smart_buildings.evaluate import create_building_meta_data, load_hybrid_environment
from smart_buildings.smart_control.utils.config_generator import generate_config
from smart_buildings.smart_control.utils.materials import draw_materials
from smart_buildings.smart_control.utils.scenario_generator import (
    check_zone_floor_areas,
    generate_scenario_from_config,
    load_scenario_from_parts,
    scenario_config_from_dict,
)


COMP_SCALE_RANGES: dict[str, Any] = dict(
    width=(315, 415),
    height=(185, 275),
    num_floors=(2, 3),
    min_room_size=(25, 35),
    room_size_span=(11, 16),
    shape_ratio=(0.28, 0.40),
    composite_coverage=(0.65, 0.85),
    composite_style="architectural",
    num_ahus=(3, 5),
    occupants_per_zone=(1, 2),
)

OOD_WEATHERS = [
    ("minneapolis_1", "fairbanks_3"),
    ("minneapolis_4", "denver_1"),
    ("minneapolis_7", "phoenix_2"),
    ("atlanta_4", "singapore_2"),
]


def _natural_key(text: str) -> list[int | str]:
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", str(text))]


def _normalize_gin_paths(cfg_path: Path) -> None:
    """Replace Windows backslashes in weather/floor/zone paths inside config.gin."""
    lines = cfg_path.read_text(encoding="utf-8").splitlines()
    out_lines: list[str] = []
    for line in lines:
        if any(k in line for k in ("weather_csv_path", "floor_plan_filepath", "zone_map_filepath")):
            out_lines.append(line.replace("\\", "/"))
        else:
            out_lines.append(line)
    cfg_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")


def _generate_competition_scale_buildings(start_seed: int, count: int, bldg_dir: Path) -> list[Path]:
    """Scan seeds >= start_seed for `count` valid competition-scale composite buildings."""
    bldg_dir.mkdir(parents=True, exist_ok=True)
    for old_yaml in bldg_dir.glob("*.yaml"):
        old_yaml.unlink()

    valid_seeds: list[int] = []
    skipped: list[int] = []
    seed = start_seed
    while len(valid_seeds) < count:
        cfg = generate_config(
            name=f"ood_{seed:04d}",
            seed=seed,
            building_shape="composite",
            **COMP_SCALE_RANGES,
        )
        try:
            check_zone_floor_areas(scenario_config_from_dict(cfg))
            valid_seeds.append(seed)
        except ValueError as err:
            skipped.append(seed)
            print(f"  skipped candidate seed {seed}: {err}")
        seed += 1
        if seed - start_seed > 50:
            raise RuntimeError("Exceeded 50 candidate seeds without finding 4 valid buildings")

    digest = hashlib.sha256(repr(valid_seeds).encode()).digest()
    materials = draw_materials(random.Random(int.from_bytes(digest[:8], "big")), len(valid_seeds))

    written: list[Path] = []
    for s, mats in zip(valid_seeds, materials):
        cfg = generate_config(
            name=f"ood_{s:04d}",
            seed=s,
            building_shape="composite",
            **COMP_SCALE_RANGES,
        )
        cfg["materials"] = mats
        out_path = bldg_dir / f"ood_{s:04d}.yaml"
        out_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
        written.append(out_path)
    print(f"Generated {len(written)} competition-scale OOD buildings (valid seeds={valid_seeds}, skipped={skipped})")
    return written


def _materialize_and_verify(
    pairings: list[tuple[Path, str]],
    scen_root_rel: str,
    warmup_steps: int = 5,
    measure_steps: int = 20,
    max_step_ms: float | None = 250.0,
) -> list[dict[str, Any]]:
    """Materialize scenarios, normalize Windows paths, verify load & steady-state latency."""
    orig_cwd = Path.cwd()
    manifest_rows: list[dict[str, Any]] = []
    try:
        os.chdir(STARTER_KIT_DIR)
        for b_path, w_name in pairings:
            b_rel = Path(os.path.relpath(b_path, STARTER_KIT_DIR)).as_posix()
            w_yaml = f"smart_buildings/weather/{w_name}.yaml"
            cfg_obj = load_scenario_from_parts(
                b_rel,
                w_yaml,
                output_base_dir=scen_root_rel,
            )
            res = generate_scenario_from_config(cfg_obj)
            scen_dir = (STARTER_KIT_DIR / res["output_dir"]).resolve()
            cfg_path = scen_dir / "config.gin"
            _normalize_gin_paths(cfg_path)

            env = load_hybrid_environment(cfg_path)
            env.metrics_path = None
            env.occupancy_normalization_constant = 0.0
            meta = create_building_meta_data(env, scen_dir)
            geom = extract_building_geometry(meta)

            # Warmup + steady-state latency smoke test
            env.reset()
            sample_act = {
                k: np.clip(np.zeros(box.shape, dtype=box.dtype), box.low, box.high).astype(box.dtype)
                for k, box in env.action_spec().items()
            }
            for _ in range(warmup_steps):
                env.step(sample_act)
            t0 = time.perf_counter()
            for _ in range(measure_steps):
                env.step(sample_act)
            step_ms = (time.perf_counter() - t0) * 1000.0 / max(1, measure_steps)
            if max_step_ms is not None and step_ms >= max_step_ms:
                raise RuntimeError(
                    f"Scenario {b_path.stem}/{w_name} too slow: {step_ms:.1f} ms/step >= {max_step_ms} ms"
                )

            wc = env.building.simulator._weather_controller
            ts0 = env.building.current_timestamp
            times = pd.date_range(ts0, periods=8640, freq="5min")
            oats_c = np.array([wc.get_current_temp(t) - 273.15 for t in times], dtype=np.float64)
            days_c = oats_c.reshape(30, 288)
            avg_swing = float(np.mean(days_c.max(axis=1) - days_c.min(axis=1)))

            b_yaml = yaml.safe_load(b_path.read_text(encoding="utf-8"))
            b_stem = b_path.stem
            row = {
                "scenario": f"{b_stem}/{w_name}",
                "building": b_stem,
                "weather": w_name,
                "shape": str(b_yaml.get("floor_plan", {}).get("building_shape", "unknown")),
                "nz": int(geom.area_m2.size),
                "na": int(len(geom.ahus)),
                "total_area_m2": float(np.sum(geom.area_m2)),
                "step_ms_steady": float(step_ms),
                "oat_min_c": float(np.min(oats_c)),
                "oat_mean_c": float(np.mean(oats_c)),
                "oat_max_c": float(np.max(oats_c)),
                "oat_avg_swing_k": avg_swing,
                "config_path": str(cfg_path),
            }
            manifest_rows.append(row)
            print(
                f"  verified {row['scenario']:28s} nz={row['nz']:3d} na={row['na']:2d} "
                f"area={row['total_area_m2']:6.0f}m2 step={row['step_ms_steady']:5.1f}ms "
                f"OAT[min={row['oat_min_c']:5.1f} mean={row['oat_mean_c']:5.1f} max={row['oat_max_c']:5.1f} swing={row['oat_avg_swing_k']:4.1f}K]"
            )
    finally:
        os.chdir(orig_cwd)
    return manifest_rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare Phase 6 OOD evaluation suites.")
    parser.add_argument(
        "--mega",
        action="store_true",
        help="Also regenerate mega-scale default run_floor_generator OOD suite.",
    )
    args = parser.parse_args()

    folds = yaml.safe_load((REPO_ROOT / "configs" / "validation_folds.yaml").read_text(encoding="utf-8"))
    ood_cfg = folds["ood_final"]
    start_seed = int(ood_cfg["start_seed"])
    count = int(ood_cfg["count"])
    assert count == 4

    ood_root = REPO_ROOT / "experiments" / "ood_scenarios"

    if args.mega or not (ood_root / "ood_manifest.json").exists():
        bldg_dir = ood_root / "buildings"
        scen_root = ood_root / "scenarios"
        bldg_dir.mkdir(parents=True, exist_ok=True)
        scen_root.mkdir(parents=True, exist_ok=True)
        candidate_seeds = [start_seed, start_seed + 1, start_seed + 2, start_seed + 4]
        cmd = [
            sys.executable,
            "-m",
            "smart_buildings.run_floor_generator",
            "--seeds",
            *[str(s) for s in candidate_seeds],
            "--output-dir",
            "../experiments/ood_scenarios/buildings",
            "--no-pdf",
        ]
        print(f"Generating {count} mega-scale OOD buildings (seeds={candidate_seeds})...")
        subprocess.run(cmd, cwd=STARTER_KIT_DIR, check=True)
        bldg_files = sorted(bldg_dir.glob("*.yaml"), key=lambda p: _natural_key(p.stem))
        pairings = [(b, w) for b, (w1, w2) in zip(bldg_files, OOD_WEATHERS) for w in (w1, w2)]
        mega_rows = _materialize_and_verify(
            pairings,
            scen_root_rel="../experiments/ood_scenarios/scenarios",
            max_step_ms=None,
        )
        mega_manifest = {
            "occupancy_seed": int(ood_cfg["occupancy_seed"]),
            "steps": int(ood_cfg["steps"]),
            "scenarios_base": "../experiments/ood_scenarios/scenarios",
            "scenarios": mega_rows,
        }
        (ood_root / "ood_manifest.json").write_text(json.dumps(mega_manifest, indent=2), encoding="utf-8")

    # Always prepare / verify the competition-scale eval_suite
    eval_root = ood_root / "eval_suite"
    eval_bldg_dir = eval_root / "buildings"
    eval_scen_dir = eval_root / "scenarios"
    eval_scen_dir.mkdir(parents=True, exist_ok=True)

    comp_files = _generate_competition_scale_buildings(start_seed, count, eval_bldg_dir)
    comp_pairings = [(b, w) for b, (w1, w2) in zip(comp_files, OOD_WEATHERS) for w in (w1, w2)]
    print("\nMaterializing & verifying 8 competition-scale OOD scenarios (< 250 ms/step)...")
    eval_rows = _materialize_and_verify(
        comp_pairings,
        scen_root_rel="../experiments/ood_scenarios/eval_suite/scenarios",
        measure_steps=5,
        max_step_ms=250.0,
    )
    eval_manifest = {
        "occupancy_seed": int(ood_cfg["occupancy_seed"]),
        "steps": int(ood_cfg["steps"]),
        "scenarios_base": "../experiments/ood_scenarios/eval_suite/scenarios",
        "scenarios": eval_rows,
    }
    eval_manifest_path = eval_root / "ood_eval_manifest.json"
    eval_manifest_path.write_text(json.dumps(eval_manifest, indent=2), encoding="utf-8")
    print(f"\nSaved competition-scale OOD manifest -> {eval_manifest_path} ({len(eval_rows)} scenarios)")


if __name__ == "__main__":
    main()
