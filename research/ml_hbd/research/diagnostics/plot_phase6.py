"""Generate 3 publication-quality Phase 6 diagnostic figures in reports/phase6/figures/."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
FIG_DIR = REPO_ROOT / "reports" / "phase6" / "figures"


def plot_ood_comparison(ood_data: dict) -> Path:
    per = ood_data["per_scenario"]
    aggs = ood_data["aggregates"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5.8), gridspec_kw={"width_ratios": [1.35, 1.0]})

    # Panel A: Per-scenario % MAE-to-0 change vs hbd (negative = improvement)
    labels = [r["scenario"].replace("/", "\n") for r in per]
    y = np.arange(len(per))
    h = 0.36
    aln_pct = [r["delta_aligned_vs_hbd_pct"] for r in per]
    val_pct = [r["delta_value_vs_hbd_pct"] for r in per]

    ax1.barh(y - h / 2, aln_pct, height=h, color="#4C78A8", label="hbd_aligned_v2 vs hbd")
    ax1.barh(y + h / 2, val_pct, height=h, color="#2E9D6F", label="hbd_value_v3 vs hbd")
    ax1.axvline(0.0, color="#333333", linewidth=1.0)
    for idx, (ap, vp) in enumerate(zip(aln_pct, val_pct)):
        off_v = -0.15 if vp < 0 else 0.12
        ha_v = "right" if vp < 0 else "left"
        ax1.text(vp + off_v, idx + h / 2, f"{vp:+.2f}%", va="center", ha=ha_v, fontsize=8.5, fontweight="bold", color="#1C6B49")
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=9)
    ax1.invert_yaxis()
    ax1.set_xlabel("% Change in 30-Day MAE-to-0 vs Baseline hbd (Negative = Better)", fontsize=10)
    ax1.set_title("A. Per-Scenario OOD Holdout Gain (8,640 steps, seed=73001)", fontsize=11, fontweight="bold")
    ax1.set_xlim(min(val_pct + [-2.0]) - 1.6, max(val_pct + aln_pct + [1.0]) + 1.4)
    ax1.grid(axis="x", linestyle="--", alpha=0.35)
    ax1.legend(loc="lower left", fontsize=9)

    # Panel B: Aggregate MAE-to-0 bars across overall_8, minneapolis_3, unused_5_strips
    groups = [
        ("Overall\n(8 OOD)", aggs["overall_8"]),
        ("Minneapolis\n(3 Strips)", aggs["minneapolis_3"]),
        ("Unused Strips\n(5 Climates)", aggs["unused_5_strips"]),
    ]
    gx = np.arange(len(groups))
    w = 0.25
    hbd_vals = [g["hbd"]["mean_mae_to_0"] for _, g in groups]
    aln_vals = [g["hbd_aligned_v2"]["mean_mae_to_0"] for _, g in groups]
    val_vals = [g["hbd_value_v3"]["mean_mae_to_0"] for _, g in groups]

    b1 = ax2.bar(gx - w, hbd_vals, width=w, color="#8C8C8C", label="hbd (Baseline)")
    b2 = ax2.bar(gx, aln_vals, width=w, color="#4C78A8", label="hbd_aligned_v2")
    b3 = ax2.bar(gx + w, val_vals, width=w, color="#2E9D6F", label="hbd_value_v3")
    for idx, (hv, vv, (_, g)) in enumerate(zip(hbd_vals, val_vals, groups)):
        ax2.text(idx - w, hv + 0.00015, f"{hv:.5f}", ha="center", va="bottom", fontsize=8)
        ax2.text(
            idx + w,
            vv + 0.00015,
            f"{vv:.5f}\n({g['delta_value_vs_hbd_pct']:+.2f}%)",
            ha="center",
            va="bottom",
            fontsize=8,
            fontweight="bold",
            color="#1C6B49",
        )
    ax2.set_xticks(gx)
    ax2.set_xticklabels([name for name, _ in groups], fontsize=9.5)
    ax2.set_ylabel("Mean MAE-to-0 (Lower = Better)", fontsize=10)
    ax2.set_title("B. Aggregate OOD Generalization (Zero Retuning)", fontsize=11, fontweight="bold")
    ax2.set_ylim(0.0, max(hbd_vals) * 1.18)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(loc="upper right", fontsize=9)

    fig.tight_layout()
    out = FIG_DIR / "ood_generalization_comparison.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def plot_explainability_importance(exp_data: dict) -> Path:
    perm_rows = exp_data["permutation_importance"]["features_ranked_by_lam_mae"][:15]
    geom_targets = exp_data["geometry_prior_weights"]["targets"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 6.2), gridspec_kw={"width_ratios": [1.15, 1.0]})

    # Panel A: Top 15 Permutation Feature Importance for lambda_MAE
    fnames = [r["feature"] for r in perm_rows]
    means = [r["lam_mae_delta_mean"] for r in perm_rows]
    stds = [r["lam_mae_delta_std"] for r in perm_rows]
    y = np.arange(len(fnames))

    colors = ["#D95F02" if m > 0.1 else ("#2E9D6F" if m > 0.01 else "#4C78A8") for m in means]
    ax1.barh(y, means, xerr=stds, height=0.68, color=colors, capsize=3, alpha=0.92)
    ax1.set_yticks(y)
    ax1.set_yticklabels(fnames, fontsize=9)
    ax1.invert_yaxis()
    ax1.set_xlabel("Delta Shadow-Price MAE (5-Repeat Permutation)", fontsize=10)
    ax1.set_title("A. Value Model Feature Importance (value_model_v1.json)", fontsize=11, fontweight="bold")
    ax1.grid(axis="x", linestyle="--", alpha=0.35)
    for idx, m in enumerate(means):
        ax1.text(m + 0.008, idx, f"{m:+.3f}", va="center", ha="left", fontsize=8)
    ax1.set_xlim(0.0, max(means) * 1.16)

    # Panel B: Heatmap of standardized Ridge weights across the 5 geometry targets
    target_order = ["cap_j_per_m2k", "u_ext_per_m", "u_int_per_m", "k_mass_per_m2", "q_mode_w_per_m2"]
    target_labels = ["cap/m2K", "u_ext/m", "u_int/m", "k_mass/m2", "q_mode/m2"]
    top_feats: list[str] = []
    for tgt in target_order:
        for item in geom_targets[tgt].get("top6_by_abs", [])[:4]:
            if item["feature"] not in top_feats:
                top_feats.append(item["feature"])

    mat = np.zeros((len(top_feats), len(target_order)), dtype=np.float64)
    for col_i, tgt in enumerate(target_order):
        coefs = geom_targets[tgt].get("all_coefs", {})
        for row_i, fn in enumerate(top_feats):
            mat[row_i, col_i] = float(coefs.get(fn, 0.0))

    vmax = max(float(np.max(np.abs(mat))), 1.0)
    im = ax2.imshow(mat, cmap="coolwarm", aspect="auto", vmin=-vmax, vmax=vmax)
    ax2.set_xticks(np.arange(len(target_labels)))
    ax2.set_xticklabels(target_labels, fontsize=9, rotation=20, ha="right")
    ax2.set_yticks(np.arange(len(top_feats)))
    ax2.set_yticklabels(top_feats, fontsize=8.5)
    ax2.set_title("B. Standardized Ridge Prior Weights (geometry_prior_v1)", fontsize=11, fontweight="bold")
    for r in range(mat.shape[0]):
        for c in range(mat.shape[1]):
            val = mat[r, c]
            txt_color = "white" if abs(val) > 0.55 * vmax else "black"
            ax2.text(c, r, f"{val:+.1f}" if abs(val) >= 10.0 else f"{val:+.2f}", ha="center", va="center", fontsize=7.5, color=txt_color)
    fig.colorbar(im, ax=ax2, fraction=0.046, pad=0.04, label="Standardized Ridge Coef")

    fig.tight_layout()
    out = FIG_DIR / "explainability_importance.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def plot_lambda_and_profiling(exp_data: dict, stress_data: dict) -> Path:
    trace = exp_data["day2_ood_trace"]["day2_trace"]
    scen_name = exp_data["day2_ood_trace"]["scenario"]

    fig = plt.figure(figsize=(15.5, 6.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.25, 1.0], height_ratios=[1.15, 0.9], hspace=0.36, wspace=0.26)
    ax_top = fig.add_subplot(gs[0, 0])
    ax_bot = fig.add_subplot(gs[1, 0], sharex=ax_top)
    ax_prof = fig.add_subplot(gs[:, 1])

    hours = [r["hour_local"] for r in trace]
    # Note: local timestamps wrap cleanly around midnight -> use continuous hours elapsed in Day 2
    hrs_elapsed = np.arange(len(trace)) * 5.0 / 60.0
    corner_lam = [r["corner_lam_raw"] for r in trace]
    interior_lam = [r["interior_lam_raw"] for r in trace]
    oat_c = [r["oat_c"] for r in trace]
    econ_flags = [r["is_free_econ"] for r in trace]

    ax_top.plot(hrs_elapsed, corner_lam, color="#D95F02", linewidth=1.8, label="Corner zones raw lambda_z")
    ax_top.plot(hrs_elapsed, interior_lam, color="#1B9E77", linewidth=1.8, label="Interior zones raw lambda_z")
    ax_top.axhline(0.3, color="#666666", linestyle=":", linewidth=1.0, label="Gate threshold (0.3)")
    for idx, flag in enumerate(econ_flags):
        if flag:
            ax_top.axvspan(hrs_elapsed[idx], hrs_elapsed[idx] + 5.0 / 60.0, color="#A6CEE3", alpha=0.22)
    ax_top_r = ax_top.twinx()
    ax_top_r.plot(hrs_elapsed, oat_c, color="#377EB8", linestyle="--", alpha=0.75, linewidth=1.3, label="OAT (C)")
    ax_top_r.set_ylabel("OAT (C)", color="#377EB8", fontsize=9)
    ax_top.set_ylabel("Shadow Price dV/dT", fontsize=9.5)
    ax_top.set_ylim(min(corner_lam) - 2.0, max(max(interior_lam), 2.0) + 4.5)
    ax_top.set_title(f"A1. Day-2 Shadow Price & OAT ({scen_name})", fontsize=10.5, fontweight="bold")
    ax_top.grid(True, linestyle="--", alpha=0.3)
    h1, l1 = ax_top.get_legend_handles_labels()
    h2, l2 = ax_top_r.get_legend_handles_labels()
    ax_top.legend(h1 + h2, l1 + l2, loc="lower right", fontsize=7.8, ncol=2)

    beta_ext = [r["beta_ext"] for r in trace]
    beta_int = [r["beta_int"] for r in trace]
    ax_bot.plot(hrs_elapsed, beta_ext, color="#7570B3", linewidth=1.8, label="RLS beta_ext (envelope U_ext scale)")
    ax_bot.plot(hrs_elapsed, beta_int, color="#E7298A", linewidth=1.8, label="RLS beta_int (inter-zone U_int scale)")
    ax_bot.set_xlabel("Day-2 Elapsed Hours (from Step 288, 5-min ticks)", fontsize=9.5)
    ax_bot.set_ylabel("2D RLS Multiplier", fontsize=9.5)
    ax_bot.set_title("A2. Online 2D Bayesian RLS Adaptation on Unseen Building", fontsize=10.5, fontweight="bold")
    ax_bot.grid(True, linestyle="--", alpha=0.3)
    ax_bot.legend(loc="best", fontsize=8.5)

    # Panel B: Policy Latency vs Building Size (Competition vs Mega-Scale)
    all_prof = stress_data["competition_scale_profiles"] + stress_data["mega_scale_profiles"]
    p_labels = [f"{r['scenario'].split('/')[0]}\n(nz={r['nz']}, na={r['na']})" for r in all_prof]
    px = np.arange(len(all_prof))
    p_mean = [r["policy_ms_mean"] for r in all_prof]
    p_p95 = [r["policy_ms_p95"] for r in all_prof]
    p_p99 = [r["policy_ms_p99"] for r in all_prof]
    env_mean = [r["env_ms_mean"] for r in all_prof]

    pw = 0.25
    ax_prof.bar(px - pw, p_mean, width=pw, color="#2E9D6F", label="Policy mean (ms/step)")
    ax_prof.bar(px, p_p95, width=pw, color="#4C78A8", label="Policy p95 (ms/step)")
    ax_prof.bar(px + pw, p_p99, width=pw, color="#E45756", label="Policy p99 (ms/step)")
    for idx, (pm, em, ovh) in enumerate(zip(p_mean, env_mean, [r["policy_overhead_pct"] for r in all_prof])):
        ax_prof.text(idx, p_p99[idx] + 0.5, f"ovh={ovh:.1f}%\n(env={em:.0f}ms)", ha="center", va="bottom", fontsize=7.5)
    ax_prof.axvline(3.5, color="#555555", linestyle="--", linewidth=1.0)
    top_y = max(p_p99) * 1.36
    ax_prof.text(1.5, top_y * 0.93, "Competition-Scale OOD", ha="center", fontsize=8.8, fontweight="bold")
    ax_prof.text(4.5, top_y * 0.93, "Mega-Scale", ha="center", fontsize=8.8, fontweight="bold")
    ax_prof.set_xticks(px)
    ax_prof.set_xticklabels(p_labels, fontsize=8, rotation=15, ha="right")
    ax_prof.set_ylabel("Policy Inference Latency (ms/step)", fontsize=10)
    ax_prof.set_title("B. HBDValueDeployPolicy Latency & Simulator Overhead", fontsize=11, fontweight="bold")
    ax_prof.set_ylim(0.0, top_y)
    ax_prof.grid(axis="y", linestyle="--", alpha=0.35)
    ax_prof.legend(loc="upper left", bbox_to_anchor=(0.01, 0.88), fontsize=8.2)

    out = FIG_DIR / "ood_lambda_and_profiling.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    ood_data = json.loads((REPO_ROOT / "experiments" / "phase6" / "ood_eval" / "ood_comparison_summary.json").read_text(encoding="utf-8"))
    exp_data = json.loads((REPO_ROOT / "experiments" / "phase6" / "explainability_summary.json").read_text(encoding="utf-8"))
    stress_data = json.loads((REPO_ROOT / "experiments" / "phase6" / "stress_test_results.json").read_text(encoding="utf-8"))

    p1 = plot_ood_comparison(ood_data)
    p2 = plot_explainability_importance(exp_data)
    p3 = plot_lambda_and_profiling(exp_data, stress_data)
    print(f"Generated plots:\n  - {p1}\n  - {p2}\n  - {p3}")


if __name__ == "__main__":
    main()
