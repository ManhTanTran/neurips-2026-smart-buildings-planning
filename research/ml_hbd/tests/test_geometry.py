"""Unit tests for research.features.geometry."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.features.geometry import FEATURE_NAMES, extract_building_geometry

SIX_SCENARIOS = [
    ("building_train_1", "atlanta_2"),
    ("building_train_2", "atlanta_3"),
    ("building_train_4", "atlanta_5"),
    ("building_train_5", "atlanta_6"),
    ("building_train_7", "atlanta_8"),
    ("building_train_8", "atlanta_1"),
]


@pytest.mark.parametrize("building_name,weather_name", SIX_SCENARIOS)
def test_geometry_matches_simulator_on_six_buildings(building_name: str, weather_name: str) -> None:
    from smart_buildings.evaluate import create_building_meta_data, load_hybrid_environment
    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        scen_dir = Path("smart_buildings/training_scenarios") / building_name / weather_name
        env = load_hybrid_environment(scen_dir / "config.gin")
        meta = create_building_meta_data(env, scen_dir)

        t0 = time.perf_counter()
        geom = extract_building_geometry(meta)
        elapsed = time.perf_counter() - t0

        bldg = env.building.simulator.building
        cv_area = (float(bldg.cv_size_cm) / 100.0) ** 2
        sim_areas = {
            name: len(coords) * cv_area
            for name, coords in bldg.room_dict.items()
            if name not in ("exterior_space", "interior_wall")
        }
        expected_areas = np.array([sim_areas[z.replace("VAV_", "room_")] for z in geom.zones])

        assert not geom.used_fallback
        assert elapsed < 0.5, f"Extraction too slow on {building_name}: {elapsed:.3f}s"
        assert np.allclose(geom.area_m2, expected_areas, atol=1e-9)

        # Symmetry and validity of adjacency
        assert geom.shared_wall_m.shape == (len(geom.zones), len(geom.zones))
        assert np.allclose(geom.shared_wall_m, geom.shared_wall_m.T, atol=1e-9)
        assert np.allclose(np.diag(geom.shared_wall_m), 0.0)
        assert np.all(geom.shared_wall_m >= 0.0)

        row_sums = geom.neighbor_weights.sum(axis=1)
        has_nbr = geom.neighbor_degree > 0
        assert np.allclose(row_sums[has_nbr], 1.0, atol=1e-9)
        assert np.allclose(row_sums[~has_nbr], 0.0, atol=1e-9)

        # Physical sanity bounds
        assert np.any(geom.ext_wall_length_m > 0.0)
        assert geom.zone_features.shape == (len(geom.zones), len(FEATURE_NAMES))
        assert np.all(np.isfinite(geom.zone_features))
        ext_frac_idx = FEATURE_NAMES.index("ext_perimeter_frac")
        rect_idx = FEATURE_NAMES.index("rectangularity")
        assert np.all((geom.zone_features[:, ext_frac_idx] >= 0.0) & (geom.zone_features[:, ext_frac_idx] <= 1.0 + 1e-9))
        assert np.all((geom.zone_features[:, rect_idx] > 0.0) & (geom.zone_features[:, rect_idx] <= 1.0 + 1e-9))
        del env
    finally:
        os.chdir(orig_cwd)


def test_synthetic_2x2_grid_exact_geometry() -> None:
    # Build a synthetic 2x2 rooms layout: each room is 4x4 interior (0), 1-CV walls (1), exterior ring (2)
    # Total grid: 2 ext + 1 wall + 4 room1 + 1 wall + 4 room2 + 1 wall + 2 ext -> 15x15
    grid = np.full((15, 15), 2, dtype=np.int32)
    grid[2:13, 2:13] = 1
    # Top-left (VAV_1), Top-right (VAV_2), Bottom-left (VAV_3), Bottom-right (VAV_4)
    grid[3:7, 3:7] = 0
    grid[3:7, 8:12] = 0
    grid[8:12, 3:7] = 0
    grid[8:12, 8:12] = 0

    meta = {
        "zone_map": grid,
        "num_floors": 1,
        "zone_action_indices": {f"VAV_{i}": {} for i in range(1, 5)},
        "ahu_zone_assignments": {"ahu_1": ["room_1", "room_2", "room_3", "room_4"]},
    }
    geom = extract_building_geometry(meta, cv_size_m=0.2)
    assert not geom.used_fallback
    # Each 4x4 room = 16 CVs = 16 * 0.04 = 0.64 m2
    assert np.allclose(geom.area_m2, 0.64)
    # Every room in 2x2 is a corner with 2 exposed sides, 2 neighbors, 0 interior
    assert np.all(geom.is_corner)
    assert not np.any(geom.is_interior)
    assert np.all(geom.num_exposed_sides == 2)
    assert np.all(geom.neighbor_degree == 2)
    # Shared wall between adjacent pairs is 4 CVs * 0.2 m = 0.8 m
    assert np.isclose(geom.shared_wall_m[0, 1], 0.8)
    assert np.isclose(geom.shared_wall_m[0, 2], 0.8)
    assert np.isclose(geom.shared_wall_m[0, 3], 0.0)


def test_missing_zone_map_graceful_fallback() -> None:
    meta = {
        "zone_map": None,
        "num_floors": 2,
        "zone_action_indices": {f"VAV_{i}": {} for i in range(1, 4)},
        "ahu_zone_assignments": {"ahu_1": ["room_1", "room_2", "room_3"]},
    }
    geom = extract_building_geometry(meta)
    assert geom.used_fallback
    assert geom.zone_features.shape == (3, len(FEATURE_NAMES))
    assert np.all(np.isfinite(geom.zone_features))
    assert np.allclose(geom.area_m2, 120.0)
