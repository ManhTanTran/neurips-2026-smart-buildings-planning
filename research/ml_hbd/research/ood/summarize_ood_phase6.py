"""Aggregate and compare Phase 6 single-pass 30-day OOD holdout manifests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
OOD_EVAL_DIR = REPO_ROOT / "experiments" / "phase6" / "ood_eval"


def _load_manifest(policy_name: str) -> dict[str, dict[str, Any]]:
    mpath = OOD_EVAL_DIR / f"{policy_name}_manifest.json"
    data = json.loads(mpath.read_text(encoding="utf-8"))
    return {row["scenario"]: row for row in data["scenarios"]}


def main() -> None:
    policies = ["hbd", "hbd_aligned_v2", "hbd_value_v3"]
    loaded = {p: _load_manifest(p) for p in policies}

    scen_order = [
        "ood_0502/minneapolis_1",
        "ood_0503/minneapolis_4",
        "ood_0504/minneapolis_7",
        "ood_0502/fairbanks_3",
        "ood_0503/denver_1",
        "ood_0504/phoenix_2",
        "ood_0505/atlanta_4",
        "ood_0505/singapore_2",
    ]
    minn_scens = [s for s in scen_order if "minneapolis" in s]
    unused_scens = [s for s in scen_order if "minneapolis" not in s]

    per_scenario: list[dict[str, Any]] = []
    for scen in scen_order:
        r_hbd = loaded["hbd"][scen]
        r_aln = loaded["hbd_aligned_v2"][scen]
        r_val = loaded["hbd_value_v3"][scen]

        m_hbd = float(r_hbd["mae_to_0"])
        m_aln = float(r_aln["mae_to_0"])
        m_val = float(r_val["mae_to_0"])

        row: dict[str, Any] = {
            "scenario": scen,
            "split": "minneapolis_proxy" if scen in minn_scens else "unused_strips",
            "nz": int(r_hbd["num_zone_temp_features"]),
            "na": int(r_hbd["num_ahus"]),
            "delta_aligned_vs_hbd_pct": float(100.0 * (m_aln - m_hbd) / m_hbd),
            "delta_value_vs_hbd_pct": float(100.0 * (m_val - m_hbd) / m_hbd),
            "delta_value_vs_aligned_pct": float(100.0 * (m_val - m_aln) / m_aln),
        }
        for pname, r in (("hbd", r_hbd), ("hbd_aligned_v2", r_aln), ("hbd_value_v3", r_val)):
            ws = r["weighted_sums"]
            row[pname] = {
                "mae_to_0": float(r["mae_to_0"]),
                "comfort_0.6": float(ws["comfort_0.6"]),
                "energy_0.2": float(ws["energy_0.2"]),
                "carbon_0.2": float(ws["carbon_0.2"]),
                "guarded_steps": int(r["guarded_steps"]),
                "sense_dead": bool(r["sense_dead"]),
                "policy_ms_per_step": float(r["policy_ms_per_step"]),
                "env_ms_per_step": float(r["env_ms_per_step"]),
            }
        per_scenario.append(row)

    def _agg(subset: list[str]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for pname in policies:
            rows = [loaded[pname][s] for s in subset]
            out[pname] = {
                "mean_mae_to_0": float(np.mean([r["mae_to_0"] for r in rows])),
                "mean_comfort_0.6": float(np.mean([r["weighted_sums"]["comfort_0.6"] for r in rows])),
                "mean_energy_0.2": float(np.mean([r["weighted_sums"]["energy_0.2"] for r in rows])),
                "mean_carbon_0.2": float(np.mean([r["weighted_sums"]["carbon_0.2"] for r in rows])),
                "total_guarded_steps": int(sum(int(r["guarded_steps"]) for r in rows)),
                "any_sense_dead": bool(any(bool(r["sense_dead"]) for r in rows)),
                "mean_policy_ms_per_step": float(np.mean([r["policy_ms_per_step"] for r in rows])),
            }
        b = out["hbd"]["mean_mae_to_0"]
        a = out["hbd_aligned_v2"]["mean_mae_to_0"]
        v = out["hbd_value_v3"]["mean_mae_to_0"]
        out["delta_aligned_vs_hbd_pct"] = float(100.0 * (a - b) / b)
        out["delta_value_vs_hbd_pct"] = float(100.0 * (v - b) / b)
        out["delta_value_vs_aligned_pct"] = float(100.0 * (v - a) / a)
        return out

    aggregates = {
        "overall_8": _agg(scen_order),
        "minneapolis_3": _agg(minn_scens),
        "unused_5_strips": _agg(unused_scens),
    }

    payload = {
        "steps": 8640,
        "occupancy_seed": 73001,
        "aggregates": aggregates,
        "per_scenario": per_scenario,
    }
    out_path = OOD_EVAL_DIR / "ood_comparison_summary.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("=" * 102)
    print(f"{'Scenario':26s} | {'hbd':>9s} | {'aligned_v2':>10s} | {'value_v3':>9s} | {'val vs hbd':>10s} | {'val vs aln':>10s} | {'pol_ms(v3)':>10s}")
    print("-" * 102)
    for row in per_scenario:
        print(
            f"{row['scenario']:26s} | "
            f"{row['hbd']['mae_to_0']:9.6f} | "
            f"{row['hbd_aligned_v2']['mae_to_0']:10.6f} | "
            f"{row['hbd_value_v3']['mae_to_0']:9.6f} | "
            f"{row['delta_value_vs_hbd_pct']:+9.2f}% | "
            f"{row['delta_value_vs_aligned_pct']:+9.2f}% | "
            f"{row['hbd_value_v3']['policy_ms_per_step']:10.2f}"
        )
    print("=" * 102)
    for label, g in aggregates.items():
        print(
            f"[{label:15s}] hbd={g['hbd']['mean_mae_to_0']:.6f} | "
            f"aligned_v2={g['hbd_aligned_v2']['mean_mae_to_0']:.6f} ({g['delta_aligned_vs_hbd_pct']:+.2f}%) | "
            f"value_v3={g['hbd_value_v3']['mean_mae_to_0']:.6f} ({g['delta_value_vs_hbd_pct']:+.2f}% vs hbd, "
            f"{g['delta_value_vs_aligned_pct']:+.2f}% vs aln) | "
            f"guarded={g['hbd_value_v3']['total_guarded_steps']} dead={g['hbd_value_v3']['any_sense_dead']}"
        )
    print(f"\nSaved -> {out_path}")


if __name__ == "__main__":
    main()
