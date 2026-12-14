"""Generate Phase 4 figures: aligned cost profiles, dev_fast_5 ablations, and dev_full_5 comparison."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.policies.hbd_aligned_policy import AlignedCostModel


def plot_cost_weights(out_path: Path) -> None:
    hours = np.arange(24)
    ew_wk = [AlignedCostModel.marginal_weights(float(h), 0, 3)[2] for h in hours]
    ew_we = [AlignedCostModel.marginal_weights(float(h), 5, 3)[2] for h in hours]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6), dpi=160)

    ax1.step(hours, ew_wk, where="post", label="Weekday ToU + Carbon (mean gas)", color="#1b9e77", linewidth=2.2)
    ax1.step(hours, ew_we, where="post", label="Weekend ToU + Carbon", color="#386cb0", linewidth=1.8, linestyle="--")
    ax1.axhline(1.9, color="#8c8c8c", linestyle=":", linewidth=1.6, label="HBD Static ELECTRIC_WEIGHT = 1.9")
    ax1.set_xlabel("Hour of Day (UTC / simulator clock)", fontsize=9.5)
    ax1.set_ylabel("W gas equivalent / W electricity", fontsize=9.5)
    ax1.set_title("4A: Time-Varying Marginal Electricity Weight", fontsize=10, fontweight="bold")
    ax1.set_xticks(range(0, 24, 3))
    ax1.grid(alpha=0.3, linestyle="--")
    ax1.legend(loc="upper left", fontsize=8)

    n_occ = np.linspace(2.0, 170.0, 200)
    _, _, _, cw_k3 = AlignedCostModel.marginal_weights(14.0, 0, 3)
    _, _, _, cw_k9 = AlignedCostModel.marginal_weights(14.0, 0, 9)
    y_k3 = np.clip(cw_k3 * np.minimum(1.0, 2.0 / n_occ), 30000.0, 200000.0)
    y_k9 = np.clip(cw_k9 * np.minimum(1.0, 2.0 / n_occ), 30000.0, 200000.0)

    ax2.plot(n_occ, y_k3 / 1000.0, label="K=3 AHUs (building_train_8, cap=2)", color="#d95f02", linewidth=2.0)
    ax2.plot(n_occ, y_k9 / 1000.0, label="K=9 AHUs (building_train_2, cap=2)", color="#7570b3", linewidth=2.0)
    ax2.axhline(30.0, color="#8c8c8c", linestyle=":", linewidth=1.6, label="HBD Static COMFORT_W_PER_K = 30k")
    ax2.set_xlabel("Total Active Occupancy (N_occ)", fontsize=9.5)
    ax2.set_ylabel("Marginal Comfort Value (kW gas / zone-K)", fontsize=9.5)
    ax2.set_title("4A: Occupancy & K-Scaled Comfort Penalty", fontsize=10, fontweight="bold")
    ax2.set_yscale("log")
    ax2.grid(alpha=0.3, linestyle="--")
    ax2.legend(loc="upper right", fontsize=8)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)


def plot_dev_fast_ablation(out_path: Path) -> None:
    specs = [
        ("Phase 1\nhbd", REPO_ROOT / "experiments" / "phase1" / "dev_fast_5" / "hbd_manifest.json", "#8c8c8c"),
        ("Phase 3\nrls_prior_risk", REPO_ROOT / "experiments" / "phase3" / "dev_fast_5" / "hbd_rls_prior_risk_manifest.json", "#386cb0"),
        ("4A\nweights", REPO_ROOT / "experiments" / "phase4" / "dev_fast_5" / "hbd_aligned_weights_manifest.json", "#a6bddb"),
        ("4A+4B\ncont", REPO_ROOT / "experiments" / "phase4" / "dev_fast_5" / "hbd_aligned_cont_manifest.json", "#74a9cf"),
        ("4C\nhws_only", REPO_ROOT / "experiments" / "phase4" / "dev_fast_5" / "hbd_aligned_hws_manifest.json", "#66c2a5"),
        ("4A+4B+4C\nfull", REPO_ROOT / "experiments" / "phase4" / "dev_fast_5" / "hbd_aligned_full_manifest.json", "#1b9e77"),
    ]
    loaded = [(lbl, json.load(p.open("r", encoding="utf-8")), col) for lbl, p, col in specs if p.exists()]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6), dpi=160)

    x = np.arange(len(loaded))
    agg_vals = [d["aggregate_mae_to_0"] for _, d, _ in loaded]
    cols = [c for _, _, c in loaded]
    bars = ax1.bar(x, agg_vals, width=0.58, color=cols, edgecolor="black", linewidth=0.5)
    for b, v in zip(bars, agg_vals):
        ax1.text(b.get_x() + b.get_width() / 2, v + 0.000015, f"{v:.5f}", ha="center", va="bottom", fontsize=8)
    ax1.set_xticks(x)
    ax1.set_xticklabels([l for l, _, _ in loaded], fontsize=8.5)
    ax1.set_ylim(min(agg_vals) * 0.96, max(agg_vals) * 1.03)
    ax1.set_ylabel("dev_fast_5 MAE-to-0", fontsize=9.5)
    ax1.set_title("Overall 5-Scenario Ablation (1,440 steps)", fontsize=10, fontweight="bold")
    ax1.grid(axis="y", alpha=0.3, linestyle="--")

    atl_vals = []
    fai_vals = []
    for _, d, _ in loaded:
        by_s = {s["scenario"].split("/")[-1]: s["mae_to_0"] for s in d["scenarios"]}
        atl_vals.append(by_s["atlanta_1"])
        fai_vals.append(by_s["fairbanks_8"])

    w = 0.35
    ax2.bar(x - w / 2, atl_vals, width=w, label="atlanta_1 (heating + boiler tank)", color="#1b9e77", edgecolor="black", linewidth=0.4)
    ax2.bar(x + w / 2, [v / 5.0 for v in fai_vals], width=w, label="fairbanks_8 / 5 (scaled)", color="#d95f02", edgecolor="black", linewidth=0.4)
    for i, (av, fv) in enumerate(zip(atl_vals, fai_vals)):
        ax2.text(i - w / 2, av + 0.00003, f"{av:.4f}", ha="center", va="bottom", fontsize=6.5, rotation=90)
        ax2.text(i + w / 2, fv / 5.0 + 0.00003, f"{fv:.4f}", ha="center", va="bottom", fontsize=6.5, rotation=90)
    ax2.set_xticks(x)
    ax2.set_xticklabels([l for l, _, _ in loaded], fontsize=8.5)
    ax2.set_ylim(0.0020, 0.00335)
    ax2.set_ylabel("Scenario MAE-to-0", fontsize=9.5)
    ax2.set_title("Heating Climates Breakdown (atlanta_1 & fairbanks_8)", fontsize=10, fontweight="bold")
    ax2.grid(axis="y", alpha=0.3, linestyle="--")
    ax2.legend(loc="upper right", fontsize=8)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)


def plot_dev_full_comparison(out_path: Path) -> None:
    specs = [
        ("Phase 1: HBD", REPO_ROOT / "experiments" / "phase1" / "dev_full_5" / "hbd_manifest.json", "#8c8c8c"),
        ("Phase 3: HBD-RLS-Risk", REPO_ROOT / "experiments" / "phase3" / "dev_full_5" / "hbd_rls_prior_risk_manifest.json", "#386cb0"),
        ("Phase 4: HBD-Aligned", REPO_ROOT / "experiments" / "phase4" / "dev_full_5" / "hbd_aligned_full_manifest.json", "#1b9e77"),
    ]
    loaded = [(lbl, json.load(p.open("r", encoding="utf-8")), col) for lbl, p, col in specs if p.exists()]
    if len(loaded) < 3:
        print("Skipping dev_full_5 plot until phase4 dev_full_5 manifest exists.")
        return

    climates = ["atlanta_1", "denver_6", "fairbanks_8", "phoenix_4", "singapore_7"]
    x_labels = climates + ["Overall\nMAE"]
    x = np.arange(len(x_labels))
    w = 0.25

    fig, ax = plt.subplots(figsize=(10.5, 4.8), dpi=160)
    for i, (lbl, d, col) in enumerate(loaded):
        by_s = {s["scenario"].split("/")[-1]: s["mae_to_0"] for s in d["scenarios"]}
        vals = [by_s[c] for c in climates] + [d["aggregate_mae_to_0"]]
        bars = ax.bar(x + (i - 1) * w, vals, width=w, label=lbl, color=col, edgecolor="black", linewidth=0.4)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.0003, f"{v:.5f}", ha="center", va="bottom", fontsize=6.8, rotation=90)

    ax.set_xticks(x)
    ax.set_xticklabels(x_labels, fontsize=9)
    ax.set_ylabel("MAE-to-0 (8,640 steps, lower is better)", fontsize=9.5)
    ax.set_title("Phase 4: 30-Day dev_full_5 Comparison (Phase 1 -> Phase 3 -> Phase 4)", fontsize=10.5, fontweight="bold")
    ax.set_ylim(0, max(s["mae_to_0"] for s in loaded[0][1]["scenarios"]) * 1.25)
    ax.grid(axis="y", alpha=0.3, linestyle="--")
    ax.legend(loc="upper right", fontsize=8.5)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)


def main() -> None:
    fig_dir = REPO_ROOT / "reports" / "phase4" / "figures"
    plot_cost_weights(fig_dir / "cost_weights_profile.png")
    plot_dev_fast_ablation(fig_dir / "phase4_dev_fast_ablation.png")
    plot_dev_full_comparison(fig_dir / "phase4_dev_full_comparison.png")
    print(f"Saved Phase 4 figures to {fig_dir}")


if __name__ == "__main__":
    main()
