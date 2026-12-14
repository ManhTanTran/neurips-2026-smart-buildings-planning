"""Generate Phase 7 publication figure: official_30 heatmap and full phase progression."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
FIG_DIR = REPO_ROOT / "reports" / "phase7" / "figures"


def _load_mae(path: Path) -> float:
    return float(json.loads(path.read_text(encoding="utf-8"))["aggregate_mae_to_0"])


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    off30 = json.loads((REPO_ROOT / "experiments" / "phase7" / "official_30_summary.json").read_text(encoding="utf-8"))
    ood = json.loads((REPO_ROOT / "experiments" / "phase6" / "ood_eval" / "ood_comparison_summary.json").read_text(encoding="utf-8"))

    dev_hbd = _load_mae(REPO_ROOT / "experiments" / "phase1" / "dev_full_5" / "hbd_manifest.json")
    dev_rls = _load_mae(REPO_ROOT / "experiments" / "phase3" / "dev_full_5" / "hbd_rls_prior_risk_manifest.json")
    dev_aln = _load_mae(REPO_ROOT / "experiments" / "phase4" / "dev_full_5" / "hbd_aligned_full_manifest.json")
    dev_val = _load_mae(REPO_ROOT / "experiments" / "phase5" / "dev_full_5" / "hbd_value_r0_manifest.json")

    ood_hbd = float(ood["aggregates"]["overall_8"]["hbd"]["mean_mae_to_0"])
    ood_aln = float(ood["aggregates"]["overall_8"]["hbd_aligned_v2"]["mean_mae_to_0"])
    ood_val = float(ood["aggregates"]["overall_8"]["hbd_value_v3"]["mean_mae_to_0"])

    off_val = float(off30["aggregate"]["mae_to_0"])
    off_pid_w = float(off30["baseline_comparison"]["pid_water"]["mae_to_0"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 5.8), gridspec_kw={"width_ratios": [1.05, 1.25]})

    # Panel A: Phase Progression across dev_full_5, OOD 8, and official_30
    # Show dev_full_5 + OOD 8 bars plus Official 30 hbd_value_v3 alongside pid_water annotation
    x_labels = [
        "P1 hbd\n(dev_full_5)",
        "P3 rls_risk\n(dev_full_5)",
        "P4 aligned\n(dev_full_5)",
        "P5 value_v3\n(dev_full_5)",
        "P6 hbd\n(OOD 8)",
        "P6 aligned_v2\n(OOD 8)",
        "P6 value_v3\n(OOD 8)",
        "P7 value_v3\n(Official 30)",
    ]
    vals = [dev_hbd, dev_rls, dev_aln, dev_val, ood_hbd, ood_aln, ood_val, off_val]
    colors = ["#8C8C8C", "#6BAED6", "#4C78A8", "#2E9D6F", "#8C8C8C", "#4C78A8", "#2E9D6F", "#1B7837"]
    x = np.arange(len(x_labels))
    bars = ax1.bar(x, vals, width=0.62, color=colors, edgecolor="#333333", linewidth=0.5)
    for idx, (b, v) in enumerate(zip(bars, vals)):
        ax1.text(b.get_x() + b.get_width() / 2.0, v + 0.00018, f"{v:.6f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold" if "value" in x_labels[idx] else "normal")

    ax1.axvline(3.5, color="#555555", linestyle="--", linewidth=0.9)
    ax1.axvline(6.5, color="#555555", linestyle="--", linewidth=0.9)
    ax1.text(1.5, max(vals) * 1.12, "dev_full_5 (b8)", ha="center", fontsize=8.8, fontweight="bold")
    ax1.text(5.0, max(vals) * 1.12, "OOD Holdout (8)", ha="center", fontsize=8.8, fontweight="bold")
    ax1.text(7.0, max(vals) * 1.12, "Official 30", ha="center", fontsize=8.8, fontweight="bold")

    pct_vs_pidw = 100.0 * (off_val - off_pid_w) / off_pid_w
    ax1.text(
        0.50,
        0.97,
        f"Official 30 vs shipped pid_water:  pid_water = {off_pid_w:.5f}  |  hbd_value_v3 = {off_val:.5f} ({pct_vs_pidw:+.2f}%)",
        transform=ax1.transAxes,
        va="top",
        ha="center",
        fontsize=8.4,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "#F4F8F4", "edgecolor": "#2E9D6F", "alpha": 0.95},
    )
    ax1.set_xticks(x)
    ax1.set_xticklabels(x_labels, fontsize=8.0, rotation=22, ha="right")
    ax1.set_ylabel("Mean MAE-to-0 (8,640 steps, Lower = Better)", fontsize=9.8)
    ax1.set_title("A. Controller Progression Across Dev, OOD & Official 30", fontsize=11, fontweight="bold")
    ax1.set_ylim(0.0, max(vals) * 1.38)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)

    # Panel B: 6 Buildings x 5 Weather Stations Heatmap on official_30
    buildings = sorted(off30["by_building"].keys())
    stations = ["atlanta", "denver", "fairbanks", "phoenix", "singapore"]
    lookup = {(r["building"], r["station"]): float(r["mae_to_0"]) for r in off30["per_scenario"]}

    mat = np.zeros((len(buildings), len(stations)), dtype=np.float64)
    for bi, b in enumerate(buildings):
        for si, st in enumerate(stations):
            mat[bi, si] = lookup[(b, st)]

    im = ax2.imshow(mat, cmap="YlOrRd", aspect="auto")
    y_labels = [f"{b} (nz={off30['by_building'][b]['nz']})" for b in buildings]
    ax2.set_yticks(np.arange(len(buildings)))
    ax2.set_yticklabels(y_labels, fontsize=9)
    ax2.set_xticks(np.arange(len(stations)))
    ax2.set_xticklabels([f"{st.title()}\n(mean={off30['by_station'][st]['mean_mae_to_0']:.5f})" for st in stations], fontsize=8.5)
    ax2.set_title(f"B. hbd_value_v3 Official 30 MAE-to-0 Heatmap (Overall={off_val:.6f})", fontsize=11, fontweight="bold")

    vmax = float(np.max(mat))
    vmin = float(np.min(mat))
    mid = vmin + 0.55 * (vmax - vmin)
    for bi in range(len(buildings)):
        for si in range(len(stations)):
            v = mat[bi, si]
            txt_c = "white" if v > mid else "black"
            ax2.text(si, bi, f"{v:.5f}", ha="center", va="center", fontsize=8.5, fontweight="bold", color=txt_c)

    fig.colorbar(im, ax=ax2, fraction=0.045, pad=0.03, label="MAE-to-0")
    fig.tight_layout()
    out = FIG_DIR / "official_30_and_progression.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Generated -> {out}")


if __name__ == "__main__":
    main()
