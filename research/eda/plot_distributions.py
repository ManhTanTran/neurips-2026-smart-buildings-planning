"""Phase 1 EDA & Bottleneck plotting script (headless Agg backend).
Produces 4 PNG figures under reports/eda/figures/:
1. weather_oat_distributions.png
2. building_materials_and_scale.png
3. shipped_baselines_30scenarios.png
4. hbd_30day_bottlenecks.png
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
INVENTORY_PATH = REPO_ROOT / "reports" / "eda" / "data_inventory.json"
DEV_FULL_DIR = REPO_ROOT / "experiments" / "phase1" / "dev_full_5"
FIG_DIR = REPO_ROOT / "reports" / "eda" / "figures"

STATION_ORDER = ["fairbanks", "minneapolis", "denver", "atlanta", "phoenix", "singapore"]
HOUR_BUCKETS = ["00-05h", "05-07h", "07-12h", "12-17h", "17-19h", "19-24h"]


def plot_weather_oat(inv: dict) -> None:
    strips = inv["weather"]["strips"]
    fig, ax = plt.subplots(figsize=(10, 5.2))

    y_pos = np.arange(len(STATION_ORDER))
    for idx, st in enumerate(STATION_ORDER):
        st_rows = [r for r in strips if r["station"] == st]
        for r in st_rows:
            is_train = r["in_training_set"]
            color = "#7f7f7f" if st == "minneapolis" else ("#1f77b4" if is_train else "#ff7f0e")
            alpha = 0.75 if is_train or st == "minneapolis" else 0.55
            ax.plot([r["min_temp_c"], r["max_temp_c"]], [idx, idx], color=color, alpha=alpha, lw=2.0)
            ax.scatter(r["mean_temp_c"], idx, color=color, s=36, zorder=3)

    # Mark comfort band (294 K = 20.85 C, 297 K = 23.85 C)
    ax.axvspan(20.85, 23.85, color="#2ca02c", alpha=0.18, label="Comfort band (20.85–23.85 °C / 294–297 K)")
    # Dummy handles for legend
    ax.plot([], [], color="#1f77b4", lw=2.5, marker="o", label="In training_set.yaml (30 strips)")
    ax.plot([], [], color="#ff7f0e", lw=2.5, marker="o", label="Unused train-station strips (10 strips)")
    ax.plot([], [], color="#7f7f7f", lw=2.5, marker="o", label="Minneapolis OOD proxy (8 strips)")

    labels = [
        f"{st.capitalize()}" + (" [OOD proxy]" if st == "minneapolis" else "")
        for st in STATION_ORDER
    ]
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Outside Air Temperature (°C)")
    ax.set_title("30-Day Weather Strip OAT Ranges & Means Across 6 Stations (48 Presets)\nSource: starter-kit/smart_buildings/weather/")
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.legend(loc="lower right", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "weather_oat_distributions.png", dpi=150)
    plt.close(fig)


def plot_buildings_and_materials(inv: dict) -> None:
    buildings = inv["buildings"]
    # Also load V (zones) from phase0 or count from training_scenarios if needed; derive V from training_scenarios gin
    sb_scen = REPO_ROOT / "starter-kit" / "smart_buildings" / "training_scenarios"
    v_counts = {}
    for b in buildings:
        name = b["name"]
        first_gin = sorted((sb_scen / name).iterdir())[0] / "config.gin"
        txt = first_gin.read_text(encoding="utf-8")
        # Count room_N tokens in ahu_*_rooms lines
        rooms = 0
        for ln in txt.splitlines():
            if ln.startswith("ahu_") and "_rooms =" in ln:
                rooms += ln.count("room_")
        v_counts[name] = rooms

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))

    names = [b["name"].replace("building_train_", "B") for b in buildings]
    vs = [v_counts[b["name"]] for b in buildings]
    ks = [b["actual_ahus"] for b in buildings]
    floors = [b["num_floors"] for b in buildings]

    sc1 = ax1.scatter(vs, ks, s=[f * 75 for f in floors], c=floors, cmap="viridis", edgecolors="black", alpha=0.85)
    for n, v, k, f in zip(names, vs, ks, floors):
        ax1.annotate(f"{n} ({f}F)", (v, k), xytext=(5, 4), textcoords="offset points", fontsize=9)
    ax1.set_xlabel("Number of Zones / VAVs (V)")
    ax1.set_ylabel("Number of Air Handlers (K)")
    ax1.set_title("Building Scale: Zones (V) vs AHUs (K)")
    ax1.grid(True, linestyle="--", alpha=0.4)
    cbar1 = fig.colorbar(sc1, ax=ax1)
    cbar1.set_label("Floors")

    us = [b["facade_u_w_m2k"] for b in buildings]
    caps = [b["envelope_capacity_mj_m3k"] for b in buildings]
    mass_rho = [b["materials"]["interior_mass_cv_density"] for b in buildings]

    sc2 = ax2.scatter(us, caps, s=[m * 10 for m in mass_rho], c=mass_rho, cmap="plasma", edgecolors="black", alpha=0.85)
    for n, u, c, m in zip(names, us, caps, mass_rho):
        ax2.annotate(f"{n} (m={m:.1f})", (u, c), xytext=(5, 4), textcoords="offset points", fontsize=9)
    ax2.set_xlabel("Effective Facade U-value (W/m²K)")
    ax2.set_ylabel("Envelope Volumetric Heat Capacity (MJ/m³K)")
    ax2.set_title("Building Envelope Material Space\n(Size & color: interior_mass_cv_density kg/m³)")
    ax2.grid(True, linestyle="--", alpha=0.4)
    cbar2 = fig.colorbar(sc2, ax=ax2)
    cbar2.set_label("Interior Mass Density (kg/m³)")

    fig.suptitle("6 Training Buildings: Structural & Thermal Diversity — Source: starter-kit/smart_buildings/buildings/", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "building_materials_and_scale.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_shipped_baselines(inv: dict) -> None:
    by_st = inv["shipped_baselines"]["by_station_mae_to_0"]
    stations = ["atlanta", "denver", "fairbanks", "phoenix", "singapore"]
    policies = ["bang_bang", "fixed_setpoint", "pid", "pid_water"]
    labels = ["bang_bang", "fixed_setpoint", "pid", "pid_water"]
    colors = ["#d62728", "#ff7f0e", "#9467bd", "#1f77b4"]

    x = np.arange(len(stations))
    width = 0.19

    fig, ax = plt.subplots(figsize=(10.5, 5.0))
    for i, (pol, lbl, col) in enumerate(zip(policies, labels, colors)):
        vals = [by_st[st][pol] for st in stations]
        ax.bar(x + (i - 1.5) * width, vals, width, label=lbl, color=col, alpha=0.9)

    ax.set_xticks(x)
    ax.set_xticklabels([s.capitalize() for s in stations])
    ax.set_ylabel("Mean |Per-Step Reward| (MAE to 0, lower is better)")
    ax.set_title(
        "Shipped Reference Baselines Across 5 Climate Stations (30 Scenarios × 8,640 Steps, Seed 17321)\n"
        "Source: starter-kit/baseline_returns.json (Diagnostic grouping)"
    )
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "shipped_baselines_30scenarios.png", dpi=150)
    plt.close(fig)


def plot_hbd_bottlenecks() -> None:
    manifest_path = DEV_FULL_DIR / "hbd_manifest.json"
    if not manifest_path.exists():
        print("Skipping hbd_30day_bottlenecks.png: hbd_manifest.json not found.")
        return

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    scenarios = manifest["scenarios"]
    scen_names = [s["scenario"].split("/")[1] for s in scenarios]

    breakdowns = []
    for s in scenarios:
        b_name, w_name = s["scenario"].split("/")
        bd_path = DEV_FULL_DIR / b_name / w_name / "hbd" / "breakdown.json"
        breakdowns.append(json.loads(bd_path.read_text(encoding="utf-8")))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))

    # Left: Reward component contributions to MAE-to-0
    x = np.arange(len(scen_names))
    comfort_mae = [abs(b["summary"]["weighted_sums"]["comfort_0.6"]) / b["summary"]["total_steps"] for b in breakdowns]
    energy_mae = [abs(b["summary"]["weighted_sums"]["energy_0.2"]) / b["summary"]["total_steps"] for b in breakdowns]
    carbon_mae = [abs(b["summary"]["weighted_sums"]["carbon_0.2"]) / b["summary"]["total_steps"] for b in breakdowns]

    ax1.bar(x, comfort_mae, label="Comfort Regret (0.6)", color="#d62728", alpha=0.9)
    ax1.bar(x, energy_mae, bottom=comfort_mae, label="Energy Cost (0.2)", color="#1f77b4", alpha=0.9)
    bottom2 = np.array(comfort_mae) + np.array(energy_mae)
    ax1.bar(x, carbon_mae, bottom=bottom2, label="Carbon Emission (0.2)", color="#2ca02c", alpha=0.9)

    for idx, tot in enumerate(bottom2 + np.array(carbon_mae)):
        ax1.text(idx, tot + 0.0003, f"{tot:.5f}", ha="center", va="bottom", fontsize=8.5)

    ax1.set_xticks(x)
    ax1.set_xticklabels(scen_names, rotation=15)
    ax1.set_ylabel("Mean |Per-Step Reward| Contribution")
    ax1.set_title("HBD 30-Day Loss by Reward Component\n(building_train_8, 8,640 steps, seed 72001)")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend()

    # Right: Hourly bucket share (%)
    bottom = np.zeros(len(scen_names))
    bucket_colors = ["#4c72b0", "#dd8452", "#55a868", "#c44e52", "#8172b3", "#937860"]
    for bkt, col in zip(HOUR_BUCKETS, bucket_colors):
        shares = [bd["hourly"][bkt]["share_pct"] for bd in breakdowns]
        ax2.bar(x, shares, bottom=bottom, label=bkt, color=col, alpha=0.9)
        bottom += np.array(shares)

    ax2.set_xticks(x)
    ax2.set_xticklabels(scen_names, rotation=15)
    ax2.set_ylabel("Share of Total Loss (%)")
    ax2.set_ylim(0, 108)
    ax2.set_title("HBD 30-Day Loss Share by Time-of-Day Bucket\n(Target windows for Hướng 1 Lookahead & Hướng 3 RLS)")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(ncol=2, fontsize=8.5, loc="upper right")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "hbd_30day_bottlenecks.png", dpi=150)
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    inv = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    plot_weather_oat(inv)
    plot_buildings_and_materials(inv)
    plot_shipped_baselines(inv)
    plot_hbd_bottlenecks()
    print(f"Generated figures in {FIG_DIR}")


if __name__ == "__main__":
    main()
