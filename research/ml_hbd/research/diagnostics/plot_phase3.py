"""Generate Phase 3 figures for LOBO priors, observer ablation, and control benchmarks."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]


def plot_lobo_prior(metrics_path: Path, out_path: Path) -> None:
    with metrics_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    models = ["hbd_default", "train_mean", "ridge", "random_forest", "hist_gbdt"]
    labels = ["HBD Default", "Train Mean", "Ridge (GroupCV)", "Random Forest", "HistGBDT"]
    colors = ["#8c8c8c", "#a6bddb", "#1b9e77", "#d95f02", "#7570b3"]
    targets = ["cap_j_per_m2k", "u_ext_per_m", "u_int_per_m", "k_mass_per_m2", "q_mode_w_per_m2"]
    tgt_labels = ["cap\n(J/m2K)", "u_ext/m\n(W/mK)", "u_int/m\n(W/mK)", "k_mass\n(W/m2K)", "q_mode\n(W/m2)", "Mean\n(5 targets)"]

    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=160)
    x = np.arange(len(tgt_labels))
    width = 0.15
    for i, (m, lbl, col) in enumerate(zip(models, labels, colors)):
        vals = [data["models"][m]["overall"][t]["nmae"] for t in targets]
        vals.append(data["models"][m]["mean_nmae_all_5"])
        offset = (i - 2.0) * width
        bars = ax.bar(x + offset, vals, width=width, label=lbl, color=col, edgecolor="black", linewidth=0.4)
        if m == data["winner"]:
            for b in bars:
                b.set_hatch("//")

    ax.set_xticks(x)
    ax.set_xticklabels(tgt_labels, fontsize=9)
    ax.set_ylabel("Normalized MAE (MAE / mean |y|)", fontsize=10)
    ax.set_title(f"Phase 3: 6-Fold LOBO Cross-Validation of Geometry Priors (Winner: {data['winner']})", fontsize=11, fontweight="bold")
    ax.grid(axis="y", alpha=0.3, linestyle="--")
    ax.legend(loc="upper right", frameon=True, fontsize=8.5)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)


def plot_observer_ablation(obs_path: Path, out_path: Path) -> None:
    with obs_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    agg = data["aggregate"]
    obs_keys = ["original", "rls_noprior", "rls_prior"]
    obs_labels = ["Original ZoneObserver", "Adaptive RLS (No Prior)", "Adaptive RLS + FoldB8 Prior"]
    colors = ["#8c8c8c", "#386cb0", "#1b9e77"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8), dpi=160, gridspec_kw={"width_ratios": [1.35, 1.0]})

    short_keys = ["mae_1step_k", "mae_day1_k", "mae_corner_k", "mae_05_07h_k", "mae_mode_change_k"]
    short_lbls = ["1-step\nAll", "Day 1\n(<24h)", "Corner\nZones", "05-07h\nRamp", "Mode\nSwitch"]
    x1 = np.arange(len(short_keys))
    w = 0.25
    for i, (ok, ol, col) in enumerate(zip(obs_keys, obs_labels, colors)):
        vals = [agg[ok][k] for k in short_keys]
        bars = ax1.bar(x1 + (i - 1) * w, vals, width=w, label=ol, color=col, edgecolor="black", linewidth=0.4)
        for b, v in zip(bars, vals):
            ax1.text(b.get_x() + b.get_width() / 2, v + 0.001, f"{v:.3f}", ha="center", va="bottom", fontsize=7)
    ax1.set_xticks(x1)
    ax1.set_xticklabels(short_lbls, fontsize=9)
    ax1.set_ylabel("Mean Absolute Temperature Error (K)", fontsize=9.5)
    ax1.set_title("1-Step & Critical Regime Accuracy (dev_fast_5)", fontsize=10, fontweight="bold")
    ax1.grid(axis="y", alpha=0.3, linestyle="--")
    ax1.legend(loc="upper left", fontsize=8)

    long_keys = ["mae_h6_30m_k", "mae_h12_1h_k"]
    long_lbls = ["Open-loop h=6 (30 min)", "Open-loop h=12 (60 min)"]
    x2 = np.arange(len(long_keys))
    for i, (ok, ol, col) in enumerate(zip(obs_keys, obs_labels, colors)):
        vals = [agg[ok][k] for k in long_keys]
        bars = ax2.bar(x2 + (i - 1) * w, vals, width=w, label=ol, color=col, edgecolor="black", linewidth=0.4)
        for b, v in zip(bars, vals):
            ax2.text(b.get_x() + b.get_width() / 2, v + 0.002, f"{v:.4f}", ha="center", va="bottom", fontsize=7.5)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(long_lbls, fontsize=9)
    ax2.set_ylabel("Open-Loop Forecast MAE (K)", fontsize=9.5)
    ax2.set_title("Multi-Step Open-Loop Drift (dev_fast_5)", fontsize=10, fontweight="bold")
    ax2.grid(axis="y", alpha=0.3, linestyle="--")

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)


def plot_control_ablation(
    p1_fast: Path,
    p3_fast_dir: Path,
    p1_full: Path,
    p3_full_dir: Path,
    out_path: Path,
) -> None:
    fast_specs = [
        ("HBD (Phase 1)", p1_fast, "#8c8c8c"),
        ("HBD-RLS (No Prior)", p3_fast_dir / "hbd_rls_noprior_manifest.json", "#386cb0"),
        ("HBD-RLS + FoldB8", p3_fast_dir / "hbd_rls_prior_manifest.json", "#66c2a5"),
        ("HBD-RLS + FoldB8 + Risk", p3_fast_dir / "hbd_rls_prior_risk_manifest.json", "#1b9e77"),
    ]
    fast_data = []
    for lbl, p, col in fast_specs:
        if p.exists():
            fast_data.append((lbl, json.load(p.open("r", encoding="utf-8")), col))

    # Find full manifests in p3_full_dir
    full_manifests = sorted(p3_full_dir.glob("*_manifest.json")) if p3_full_dir.exists() else []
    has_full = p1_full.exists() and len(full_manifests) > 0

    ncols = 2 if has_full else 1
    fig, axes = plt.subplots(1, ncols, figsize=(12.5 if has_full else 7.2, 4.8), dpi=160)
    if ncols == 1:
        axes = [axes]

    ax = axes[0]
    climates = ["atlanta_1", "denver_6", "fairbanks_8", "phoenix_4", "singapore_7"]
    x_labels = climates + ["Overall\nMAE"]
    x = np.arange(len(x_labels))
    w = 0.19
    for i, (lbl, d, col) in enumerate(fast_data):
        by_sc = {s["scenario"].split("/")[-1]: s["mae_to_0"] for s in d["scenarios"]}
        vals = [by_sc[c] for c in climates] + [d["aggregate_mae_to_0"]]
        offset = (i - (len(fast_data) - 1) / 2.0) * w
        ax.bar(x + offset, vals, width=w, label=lbl, color=col, edgecolor="black", linewidth=0.4)
    ax.set_xticks(x)
    ax.set_xticklabels(x_labels, fontsize=8.5)
    ax.set_ylabel("MAE-to-0 (lower is better)", fontsize=9.5)
    ax.set_title("dev_fast_5 Paired Control Ablation (1,440 steps)", fontsize=10, fontweight="bold")
    ax.grid(axis="y", alpha=0.3, linestyle="--")
    ax.legend(loc="upper right", fontsize=8)

    if has_full:
        ax_f = axes[1]
        full_specs = [("HBD (Phase 1)", json.load(p1_full.open("r", encoding="utf-8")), "#8c8c8c")]
        for fm in full_manifests:
            fd = json.load(fm.open("r", encoding="utf-8"))
            full_specs.append((fd["policy_name"], fd, "#1b9e77"))
        wf = 0.34
        for i, (lbl, d, col) in enumerate(full_specs):
            by_sc = {s["scenario"].split("/")[-1]: s["mae_to_0"] for s in d["scenarios"]}
            vals = [by_sc[c] for c in climates] + [d["aggregate_mae_to_0"]]
            offset = (i - (len(full_specs) - 1) / 2.0) * wf
            bars = ax_f.bar(x + offset, vals, width=wf, label=lbl, color=col, edgecolor="black", linewidth=0.4)
            for b, v in zip(bars, vals):
                ax_f.text(b.get_x() + b.get_width() / 2, v + 0.0003, f"{v:.5f}", ha="center", va="bottom", fontsize=6.5, rotation=90)
        ax_f.set_xticks(x)
        ax_f.set_xticklabels(x_labels, fontsize=8.5)
        ax_f.set_ylabel("MAE-to-0 (lower is better)", fontsize=9.5)
        ax_f.set_title("dev_full_5 30-Day Benchmark (8,640 steps)", fontsize=10, fontweight="bold")
        ax_f.set_ylim(0, max(s["mae_to_0"] for s in full_specs[0][1]["scenarios"]) * 1.25)
        ax_f.grid(axis="y", alpha=0.3, linestyle="--")
        ax_f.legend(loc="upper right", fontsize=8)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)


def main() -> None:
    fig_dir = REPO_ROOT / "reports" / "phase3" / "figures"
    plot_lobo_prior(
        REPO_ROOT / "reports" / "phase3" / "lobo_prior_metrics.json",
        fig_dir / "lobo_prior_comparison.png",
    )
    plot_observer_ablation(
        REPO_ROOT / "experiments" / "phase3" / "observer_ablation.json",
        fig_dir / "observer_ablation_comparison.png",
    )
    plot_control_ablation(
        REPO_ROOT / "experiments" / "phase1" / "dev_fast_5" / "hbd_manifest.json",
        REPO_ROOT / "experiments" / "phase3" / "dev_fast_5",
        REPO_ROOT / "experiments" / "phase1" / "dev_full_5" / "hbd_manifest.json",
        REPO_ROOT / "experiments" / "phase3" / "dev_full_5",
        fig_dir / "dev_control_ablation.png",
    )
    print(f"Saved Phase 3 figures to {fig_dir}")


if __name__ == "__main__":
    main()
