"""Phase 2 plotting script (headless Agg backend).
Produces 2 figures under reports/phase2/figures/:
1. geometry_zones_profile.png
2. observer_error_diagnosis.png
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.features.geometry import extract_building_geometry

SIX_SCENARIOS = [
    ("building_train_1", "atlanta_2"),
    ("building_train_2", "atlanta_3"),
    ("building_train_4", "atlanta_5"),
    ("building_train_5", "atlanta_6"),
    ("building_train_7", "atlanta_8"),
    ("building_train_8", "atlanta_1"),
]

DIAG_PATH = REPO_ROOT / "experiments" / "phase2" / "observer_diagnosis.json"
FIG_DIR = REPO_ROOT / "reports" / "phase2" / "figures"
HOUR_BUCKETS = ["00-05h", "05-07h", "07-12h", "12-17h", "17-19h", "19-24h"]


def plot_geometry_profile() -> dict:
    from smart_buildings.evaluate import create_building_meta_data, load_hybrid_environment

    orig_cwd = Path.cwd()
    b_labels = []
    areas_list = []
    ext_ratios_list = []
    deg_list = []
    exposure_counts = {"interior": [], "perimeter_1": [], "corner_2plus": []}
    summary_stats = {}

    try:
        os.chdir(STARTER_KIT_DIR)
        for b_name, w_name in SIX_SCENARIOS:
            scen_dir = Path("smart_buildings/training_scenarios") / b_name / w_name
            env = load_hybrid_environment(scen_dir / "config.gin")
            meta = create_building_meta_data(env, scen_dir)
            geom = extract_building_geometry(meta)
            b_labels.append(b_name.replace("building_train_", "B"))
            areas_list.append(geom.area_m2)
            ext_ratios_list.append(geom.ext_ratio_inv_m)
            deg_list.append(geom.neighbor_degree)
            n_int = int(np.sum(geom.is_interior))
            n_cor = int(np.sum(geom.is_corner))
            n_per = int(len(geom.zones) - n_int - n_cor)
            exposure_counts["interior"].append(n_int)
            exposure_counts["perimeter_1"].append(n_per)
            exposure_counts["corner_2plus"].append(n_cor)
            summary_stats[b_name] = {
                "nz": len(geom.zones),
                "interior": n_int,
                "perimeter_1": n_per,
                "corner_2plus": n_cor,
                "mean_ext_ratio": float(np.mean(geom.ext_ratio_inv_m)),
                "max_ext_ratio": float(np.max(geom.ext_ratio_inv_m)),
                "mean_degree": float(np.mean(geom.neighbor_degree)),
                "total_area_m2": float(np.sum(geom.area_m2)),
            }
            del env
    finally:
        os.chdir(orig_cwd)

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.5, 4.6))

    # (a) Zone floor area boxplot
    ax1.boxplot(areas_list, tick_labels=b_labels, patch_artist=True,
                boxprops=dict(facecolor="#4c72b0", alpha=0.75))
    ax1.set_ylabel("Zone Floor Area (m²)")
    ax1.set_title("(a) Zone Floor Area Distribution")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    # (b) Exterior exposure counts stacked
    x = np.arange(len(b_labels))
    c_int = np.array(exposure_counts["interior"])
    c_per = np.array(exposure_counts["perimeter_1"])
    c_cor = np.array(exposure_counts["corner_2plus"])
    ax2.bar(x, c_int, label="Interior (0 sides)", color="#55a868", alpha=0.9)
    ax2.bar(x, c_per, bottom=c_int, label="Perimeter (1 side)", color="#dd8452", alpha=0.9)
    ax2.bar(x, c_cor, bottom=c_int + c_per, label="Corner (2+ sides)", color="#c44e52", alpha=0.9)
    ax2.set_xticks(x)
    ax2.set_xticklabels(b_labels)
    ax2.set_ylabel("Number of Zones")
    ax2.set_title("(b) Zone Exterior Wall Exposure Mix")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(fontsize=8.5)

    # (c) Exterior wall-to-area ratio boxplot
    ax3.boxplot(ext_ratios_list, tick_labels=b_labels, patch_artist=True,
                boxprops=dict(facecolor="#dd8452", alpha=0.75))
    ax3.set_ylabel("Exterior Wall / Area Ratio (m⁻¹)")
    ax3.set_title("(c) Exterior Exposure Intensity (ext_wall / area)")
    ax3.grid(axis="y", linestyle="--", alpha=0.4)

    fig.suptitle("Geometric & Topological Profiles Across 6 Training Buildings — Source: research/features/geometry.py", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "geometry_zones_profile.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    return summary_stats


def plot_observer_diagnosis() -> None:
    data = json.loads(DIAG_PATH.read_text(encoding="utf-8"))
    scenarios = data["scenarios"]
    short_names = [
        s["scenario"].replace("building_train_", "B").replace("/", "\n")
        for s in scenarios
    ]
    x = np.arange(len(scenarios))

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.5))
    ax1, ax2, ax3, ax4 = axes.ravel()

    # (a) Multi-step rollout MAE (h=1, 3, 6, 12)
    horizons = ["h_1", "h_3", "h_6", "h_12"]
    h_labels = ["h=1 (5 min)", "h=3 (15 min)", "h=6 (30 min)", "h=12 (60 min)"]
    h_colors = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728"]
    width = 0.19
    for idx, (hk, hl, col) in enumerate(zip(horizons, h_labels, h_colors)):
        vals = [s["multistep"][hk]["mae"] for s in scenarios]
        ax1.bar(x + (idx - 1.5) * width, vals, width, label=hl, color=col, alpha=0.9)
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_names, fontsize=8.5)
    ax1.set_ylabel("Open-Loop Temperature MAE (K)")
    ax1.set_title("(a) Original ZoneObserver Open-Loop Rollout Drift")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend(fontsize=8.5)

    # (b) Day 1 cold-start vs Days 2-5 1-step MAE
    d1 = [s["day1_1step"]["mae"] for s in scenarios]
    d25 = [s["days2_5_1step"]["mae"] for s in scenarios]
    ax2.bar(x - 0.18, d1, 0.35, label="Day 1 (k < 288, cold-start)", color="#c44e52", alpha=0.9)
    ax2.bar(x + 0.18, d25, 0.35, label="Days 2–5 (k ≥ 288)", color="#4c72b0", alpha=0.9)
    ax2.set_xticks(x)
    ax2.set_xticklabels(short_names, fontsize=8.5)
    ax2.set_ylabel("1-Step Temperature MAE (K)")
    ax2.set_title("(b) Day 1 Cold-Start vs Steady Days 2–5 (ML Prior Headroom)")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(fontsize=8.5)

    # (c) 1-step MAE by hour bucket across key scenarios
    for s in scenarios:
        vals = [s["hourly_1step"][b]["mae"] for b in HOUR_BUCKETS]
        ax3.plot(HOUR_BUCKETS, vals, marker="o", lw=1.8, label=s["scenario"].replace("building_train_", "B"))
    ax3.set_ylabel("1-Step Temperature MAE (K)")
    ax3.set_title("(c) 1-Step Prediction Error by Time-of-Day Bucket")
    ax3.grid(True, linestyle="--", alpha=0.4)
    ax3.legend(fontsize=7.8, ncol=2)

    # (d) Residual physics correlations
    corr_keys = [
        ("corr_err_vs_oat_gap", "OAT - T"),
        ("corr_err_vs_ext_x_oat_gap", "ext_ratio * (OAT - T)"),
        ("corr_err_vs_nbr_gap", "T_nbr - T"),
        ("corr_err_vs_oat_delta_1h", "dOAT_1h"),
    ]
    c_width = 0.19
    c_cols = ["#4c72b0", "#c44e52", "#55a868", "#8172b3"]
    for idx, ((ck, clbl), col) in enumerate(zip(corr_keys, c_cols)):
        vals = [s["residual_correlations"][ck] for s in scenarios]
        ax4.bar(x + (idx - 1.5) * c_width, vals, c_width, label=clbl, color=col, alpha=0.9)
    ax4.axhline(0.0, color="black", lw=0.8)
    ax4.set_xticks(x)
    ax4.set_xticklabels(short_names, fontsize=8.5)
    ax4.set_ylabel("Pearson Correlation with 1-Step Residual")
    ax4.set_title("(d) Residual Correlation with Missing Physical Regressors")
    ax4.grid(axis="y", linestyle="--", alpha=0.4)
    ax4.legend(fontsize=8.5)

    fig.suptitle("Phase 2 Diagnosis of Original HBD ZoneObserver (1,440 Steps, Seed 72001)", y=1.01)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "observer_error_diagnosis.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    geom_stats = plot_geometry_profile()
    (REPO_ROOT / "experiments" / "phase2" / "geometry_summary.json").write_text(
        json.dumps(geom_stats, indent=2), encoding="utf-8"
    )
    if DIAG_PATH.exists():
        plot_observer_diagnosis()
    print(f"Generated Phase 2 figures in {FIG_DIR}")


if __name__ == "__main__":
    main()
