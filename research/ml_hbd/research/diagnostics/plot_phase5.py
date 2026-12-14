"""Generate Phase 5 Value-Guided HBD / ADP diagnostic figures in reports/phase5/figures/."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys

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

from research.eval_runner import _set_occupancy_seed
from research.policies.hbd_value_policy import HBDValueFoldB8R0Policy
from smart_buildings.evaluate import create_building_meta_data, initialize_policy, load_hybrid_environment

OUT_DIR = REPO_ROOT / "reports" / "phase5" / "figures"


def plot_cv_comparison() -> None:
    cv0 = json.loads((REPO_ROOT / "reports" / "phase5" / "value_cv_metrics.json").read_text(encoding="utf-8"))
    cv1 = json.loads((REPO_ROOT / "reports" / "phase5" / "value_cv_metrics_dagger.json").read_text(encoding="utf-8"))

    labels = [
        "SplinePoly\nRidge",
        "HistGBDT\n(FD)",
        "HistGBDT\n(Direct)",
        "EntityMLP\n(Grad)",
        "EntityMLP\n(Direct R0)",
        "EntityMLP\n(DAgger R1)",
    ]
    sources = [
        ("spline_poly_ridge", cv0),
        ("hist_gbdt_fd", cv0),
        ("hist_gbdt_direct", cv0),
        ("entity_mlp_grad", cv0),
        ("entity_mlp_direct", cv0),
        ("entity_mlp_direct", cv1),
    ]

    x = np.arange(len(labels))
    w = 0.36
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.5))

    specs = [
        (axes[0, 0], "lam_mae", 1.0, "Shadow Price MAE (gas-W / m²·K) ↓", "5-Fold LOBO vs LOWO: Shadow Price Error", True),
        (axes[0, 1], "lam_sign_acc", 100.0, "Sign Accuracy (%) on |λ| > 2 ↑", "5-Fold LOBO vs LOWO: Sign Accuracy", False),
        (axes[1, 0], "val_mae", 1.0, "Value Function MAE (gas-W / m²) ↓", "DAgger-FVI Effect on Value Error", False),
        (axes[1, 1], "val_r2", 1.0, "Value Function R² ↑", "DAgger-FVI Effect on Value R²", False),
    ]

    for ax, key, scale, ylabel, title, show_legend in specs:
        lobo_vals = [src["lobo"][m][key] * scale for m, src in sources]
        lowo_vals = [src["lowo"][m][key] * scale for m, src in sources]
        ax.bar(x - w / 2, lobo_vals, width=w, label="5-Fold LOBO (Unseen Building)", color="#2b6cb0")
        ax.bar(x + w / 2, lowo_vals, width=w, label="5-Fold LOWO (Unseen Climate)", color="#dd6b20")
        for xi, v1, v2 in zip(x, lobo_vals, lowo_vals):
            fmt = "{:.1f}" if scale == 100.0 or v1 >= 10 else "{:.2f}"
            ax.text(xi - w / 2, v1 + 0.02 * max(max(lobo_vals), 1e-6), fmt.format(v1), ha="center", va="bottom", fontsize=7.5)
            ax.text(xi + w / 2, v2 + 0.02 * max(max(lowo_vals), 1e-6), fmt.format(v2), ha="center", va="bottom", fontsize=7.5)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8.5)
        ax.set_ylabel(ylabel, fontsize=9.5)
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.grid(axis="y", alpha=0.25)
        if show_legend:
            ax.legend(fontsize=8.5, loc="upper right")

    fig.suptitle("Phase 5 ML Benchmark: SplinePolyRidge vs HistGBDT vs EntityMLP (Round 0 & DAgger-FVI R1)", fontsize=12.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "value_model_cv_comparison.png", dpi=160)
    plt.close(fig)


def plot_shadow_price_profiles() -> None:
    climates = [
        ("denver_6", "Denver (Swing +22.1°C)", "#1b9e77"),
        ("phoenix_4", "Phoenix (+34.4°C)", "#d95f02"),
        ("singapore_7", "Singapore (+27.5°C)", "#e7298a"),
        ("atlanta_1", "Atlanta (+9.6°C)", "#7570b3"),
        ("fairbanks_8", "Fairbanks (-10.6°C)", "#386cb0"),
    ]
    orig_cwd = Path.cwd()
    traces = {}
    zone_traces = {}
    try:
        os.chdir(STARTER_KIT_DIR)
        for weather, label, color in climates:
            scen_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / "building_train_8" / weather
            env = load_hybrid_environment(scen_dir / "config.gin")
            env.metrics_path = None
            env.occupancy_normalization_constant = 0.0
            _set_occupancy_seed(env, 72001)
            meta = create_building_meta_data(env, scen_dir)
            pol = initialize_policy(HBDValueFoldB8R0Policy, meta, env.action_spec())
            obs, _ = env.reset()
            is_corner = pol.geom.is_corner.astype(bool)

            hourly_mean = {h: [] for h in range(24)}
            hourly_corner = {h: [] for h in range(24)}
            hourly_interior = {h: [] for h in range(24)}

            for k in range(576):
                act = pol.get_action(obs)
                if k >= 288:
                    # Retrieve raw unclipped per-m2 shadow price for full signed visualization
                    ema24, trend6, swing24 = pol._step_oat_stats
                    mass_vec = pol.mass if pol.mass is not None else pol._current_estimate
                    u_ext, k_mass, u_int = pol.observer.conductances()
                    from research.value.features import build_zone_value_features

                    X = build_zone_value_features(
                        temp=pol._current_estimate,
                        mass=mass_vec,
                        comfort=pol.comfort,
                        oat_z=pol._step_oat_z,
                        oat_ema24=ema24,
                        oat_trend6=trend6,
                        oat_swing24=swing24,
                        now_flag=pol._step_now,
                        wait_hours=pol._hours_to_start(pol._step_hour, pol._step_day),
                        hour=pol._step_hour,
                        day=pol._step_day,
                        day_end=pol.day_end,
                        n_ahus=pol.na,
                        gain=pol.observer.gain,
                        u_ext=u_ext,
                        k_mass=k_mass,
                        u_int=u_int,
                        area=pol.area,
                        ext_perim_ratio=pol._ext_perim_ratio,
                        is_corner=pol._is_corner,
                        released=pol.released,
                        current_occ=pol._current_occ,
                        peak_occ=pol.peak,
                        elec_weight_now=pol._step_elec_weight,
                    )
                    _, lam_m2 = pol.value_model.predict_value_and_lambda(X)
                    hr = int(pol._step_hour) % 24
                    hourly_mean[hr].append(float(np.mean(lam_m2)))
                    if np.any(is_corner):
                        hourly_corner[hr].append(float(np.mean(lam_m2[is_corner])))
                    if np.any(~is_corner):
                        hourly_interior[hr].append(float(np.mean(lam_m2[~is_corner])))
                obs, _, term, trunc, _ = env.step(act)
                if term or trunc:
                    break

            hours = np.arange(24)
            traces[weather] = (hours, [np.mean(hourly_mean[h]) for h in hours], label, color)
            if weather in ("denver_6", "fairbanks_8"):
                zone_traces[weather] = (
                    hours,
                    [np.mean(hourly_corner[h]) for h in hours],
                    [np.mean(hourly_interior[h]) for h in hours],
                )
    finally:
        os.chdir(orig_cwd)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    for weather, _, _ in climates:
        h, vals, label, color = traces[weather]
        ax1.plot(h, vals, marker="o", markersize=3.5, linewidth=2.0, label=label, color=color)
    ax1.axhline(0.0, color="black", linestyle="--", linewidth=0.9, alpha=0.6)
    ax1.axvspan(6, 19, color="#edf2f7", alpha=0.6, label="Occupied Comfort (06-19h)")
    ax1.set_xlabel("Local Hour of Day", fontsize=10)
    ax1.set_ylabel("Shadow Price λ_z (gas-W / m²·K)", fontsize=10)
    ax1.set_title("24h Learned Shadow Prices Across 5 Climates (b8)", fontsize=11, fontweight="bold")
    ax1.set_xticks(range(0, 24, 3))
    ax1.grid(alpha=0.25)
    ax1.legend(fontsize=8.5, loc="best")

    h_d, c_d, i_d = zone_traces["denver_6"]
    h_f, c_f, i_f = zone_traces["fairbanks_8"]
    ax2.plot(h_d, i_d, "-", linewidth=2.2, color="#1b9e77", label="Denver Interior Zones")
    ax2.plot(h_d, c_d, "--", linewidth=2.0, color="#1b9e77", label="Denver Corner Zones")
    ax2.plot(h_f, i_f, "-", linewidth=2.2, color="#386cb0", label="Fairbanks Interior Zones")
    ax2.plot(h_f, c_f, "--", linewidth=2.0, color="#386cb0", label="Fairbanks Corner Zones")
    ax2.axhline(0.0, color="black", linestyle="--", linewidth=0.9, alpha=0.6)
    ax2.axvspan(6, 19, color="#edf2f7", alpha=0.6)
    ax2.set_xlabel("Local Hour of Day", fontsize=10)
    ax2.set_ylabel("Shadow Price λ_z (gas-W / m²·K)", fontsize=10)
    ax2.set_title("Corner vs Interior Zone Differentiation", fontsize=11, fontweight="bold")
    ax2.set_xticks(range(0, 24, 3))
    ax2.grid(alpha=0.25)
    ax2.legend(fontsize=8.5, loc="best")

    fig.tight_layout()
    fig.savefig(OUT_DIR / "shadow_price_profiles.png", dpi=160)
    plt.close(fig)


def plot_dev_full_comparison() -> None:
    entries = [
        ("Phase 1: HBD", REPO_ROOT / "experiments" / "phase1" / "dev_full_5" / "hbd_manifest.json", "#718096"),
        ("Phase 3: RLS+Prior+Risk", REPO_ROOT / "experiments" / "phase3" / "dev_full_5" / "hbd_rls_prior_risk_manifest.json", "#3182ce"),
        ("Phase 4: Aligned", REPO_ROOT / "experiments" / "phase4" / "dev_full_5" / "hbd_aligned_full_manifest.json", "#d69e2e"),
        ("Phase 5: Value-Guided ADP", REPO_ROOT / "experiments" / "phase5" / "dev_full_5" / "hbd_value_r0_manifest.json", "#1b9e77"),
    ]
    manifests = [(label, json.loads(path.read_text(encoding="utf-8")), color) for label, path, color in entries]
    scenarios = ["atlanta_1", "denver_6", "phoenix_4", "singapore_7", "fairbanks_8"]
    labels = ["Atlanta", "Denver", "Phoenix", "Singapore", "Fairbanks", "OVERALL"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), gridspec_kw={"width_ratios": [1.35, 1.0]})
    x = np.arange(len(labels))
    w = 0.20

    for idx, (pname, man, color) in enumerate(manifests):
        by_scen = {s["scenario"].split("/")[-1]: s["mae_to_0"] for s in man["scenarios"]}
        vals = [by_scen[sc] for sc in scenarios] + [man["aggregate_mae_to_0"]]
        pos = x + (idx - 1.5) * w
        ax1.bar(pos, vals, width=w, label=pname, color=color)

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9.5)
    ax1.set_ylabel("30-Day MAE-to-0 (lower is better)", fontsize=10)
    ax1.set_title("dev_full_5 (8,640 steps): Phase 1 → Phase 5 Progression", fontsize=11, fontweight="bold")
    ax1.grid(axis="y", alpha=0.25)
    ax1.legend(fontsize=8.5, loc="upper left")

    # Right panel: Relative % reduction vs Phase 1 HBD & vs Phase 4 Aligned
    p1 = manifests[0][1]
    p4 = manifests[2][1]
    p5 = manifests[3][1]
    p1_map = {s["scenario"].split("/")[-1]: s["mae_to_0"] for s in p1["scenarios"]}
    p4_map = {s["scenario"].split("/")[-1]: s["mae_to_0"] for s in p4["scenarios"]}
    p5_map = {s["scenario"].split("/")[-1]: s["mae_to_0"] for s in p5["scenarios"]}

    red_vs_p1 = [100.0 * (p1_map[sc] - p5_map[sc]) / p1_map[sc] for sc in scenarios] + [
        100.0 * (p1["aggregate_mae_to_0"] - p5["aggregate_mae_to_0"]) / p1["aggregate_mae_to_0"]
    ]
    red_vs_p4 = [100.0 * (p4_map[sc] - p5_map[sc]) / p4_map[sc] for sc in scenarios] + [
        100.0 * (p4["aggregate_mae_to_0"] - p5["aggregate_mae_to_0"]) / p4["aggregate_mae_to_0"]
    ]

    w2 = 0.36
    ax2.bar(x - w2 / 2, red_vs_p1, width=w2, label="Gain vs Phase 1 HBD (%)", color="#2b6cb0")
    ax2.bar(x + w2 / 2, red_vs_p4, width=w2, label="Gain vs Phase 4 Aligned (%)", color="#1b9e77")
    for xi, v1, v4 in zip(x, red_vs_p1, red_vs_p4):
        ax2.text(xi - w2 / 2, v1 + 0.12, f"{v1:+.2f}%", ha="center", va="bottom", fontsize=7.5)
        ax2.text(xi + w2 / 2, v4 + 0.12, f"{v4:+.2f}%", ha="center", va="bottom", fontsize=7.5)

    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=9.5)
    ax2.set_ylabel("Regret Reduction (%) ↑", fontsize=10)
    ax2.set_title("Phase 5 Improvement Breakdown (Zero Regression)", fontsize=11, fontweight="bold")
    ax2.set_ylim(0.0, max(red_vs_p1) + 1.4)
    ax2.grid(axis="y", alpha=0.25)
    ax2.legend(fontsize=8.5, loc="upper right")

    fig.tight_layout()
    fig.savefig(OUT_DIR / "phase5_dev_full_comparison.png", dpi=160)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    plot_cv_comparison()
    plot_shadow_price_profiles()
    plot_dev_full_comparison()
    print(f"Saved Phase 5 figures to {OUT_DIR}")


if __name__ == "__main__":
    main()
