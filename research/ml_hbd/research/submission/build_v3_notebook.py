"""Build self-contained offline Kaggle v3 submission notebook (kaggle_submission/hbd-value-v3.ipynb).

Combines:
- Apache-2.0 HBD baseline (research/baselines/hbd_policy.py + LICENSE_HBD_APACHE2.txt)
- Geometry feature extractor (research/features/geometry.py)
- Full 6-building Ridge deployment prior (research/models/geometry_prior_v1.json)
- 2D Flux-Conserving AdaptiveRLSObserver & HBDRLSRiskPolicy (research/policies/hbd_rls_policy.py)
- Phase 4 AlignedCostModel & HBDAlignedPolicy (research/policies/hbd_aligned_policy.py)
- Phase 5 pure-NumPy causal features, EntityMLP ValueModel, & HBDValueDeployPolicy
- Full 6-building EntityMLP value/shadow-price deployment model (research/models/value_model_v1.json)
- Kaggle competition SubmissionPolicy & SmartBuildingsInferenceServer entrypoints

Does NOT submit or upload anything to Kaggle.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.submission.build_v1_notebook import _strip_local_imports, _to_nb_lines


def _strip_all_local_imports(source: str) -> str:
    """Strip both single-line and parenthesized multi-line `from research...` blocks."""
    lines: list[str] = []
    skip_paren = False
    for line in source.splitlines():
        st = line.strip()
        if skip_paren:
            if ")" in st:
                skip_paren = False
            continue
        if st.startswith("from research."):
            if "(" in st and ")" not in st:
                skip_paren = True
            continue
        lines.append(line)
    return _strip_local_imports("\n".join(lines))


def build_notebook(
    out_path: Path = REPO_ROOT / "experiments" / "notebooks" / "hbd-value-v3.ipynb",
) -> Path:
    """Assemble and serialize the self-contained Phase 5 Kaggle v3 notebook."""
    prior_path = REPO_ROOT / "research" / "models" / "geometry_prior_v1.json"
    value_path = REPO_ROOT / "research" / "models" / "value_model_v1.json"
    with prior_path.open("r", encoding="utf-8") as f:
        prior_spec = json.load(f)
    with value_path.open("r", encoding="utf-8") as f:
        value_spec = json.load(f)

    geom_src = _strip_all_local_imports((REPO_ROOT / "research" / "features" / "geometry.py").read_text(encoding="utf-8"))
    hbd_src = _strip_all_local_imports((REPO_ROOT / "research" / "baselines" / "hbd_policy.py").read_text(encoding="utf-8"))
    rls_src = _strip_all_local_imports((REPO_ROOT / "research" / "policies" / "hbd_rls_policy.py").read_text(encoding="utf-8"))
    aligned_src = _strip_all_local_imports(
        (REPO_ROOT / "research" / "policies" / "hbd_aligned_policy.py").read_text(encoding="utf-8")
    )
    val_feat_src = _strip_all_local_imports((REPO_ROOT / "research" / "value" / "features.py").read_text(encoding="utf-8"))
    val_mdl_src = _strip_all_local_imports((REPO_ROOT / "research" / "value" / "models.py").read_text(encoding="utf-8"))
    val_pol_src = _strip_all_local_imports(
        (REPO_ROOT / "research" / "policies" / "hbd_value_policy.py").read_text(encoding="utf-8")
    )
    apache_license = (REPO_ROOT / "research" / "baselines" / "LICENSE_HBD_APACHE2.txt").read_text(encoding="utf-8")

    # Patch embedded fallbacks cleanly
    rls_src = rls_src.replace(
        'PRIOR_PATH: Path | None = REPO_ROOT / "research" / "models" / "geometry_prior_v1.json"',
        "PRIOR_PATH: Path | None = None",
    )
    rls_src = rls_src.replace(
        'PRIOR_PATH = REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / "fold_building_train_8.json"',
        "PRIOR_PATH = None",
    )
    rls_src = rls_src.replace(
        "if self.USE_PRIOR and self.PRIOR_PATH is not None and Path(self.PRIOR_PATH).exists():\n"
        "            prior_model = GeometryPriorModel.from_json(self.PRIOR_PATH)\n"
        "            self._prior_preds = prior_model.predict(self.geom)",
        "if self.USE_PRIOR:\n"
        "            if self.PRIOR_PATH is not None and Path(self.PRIOR_PATH).exists():\n"
        "                prior_model = GeometryPriorModel.from_json(self.PRIOR_PATH)\n"
        "                self._prior_preds = prior_model.predict(self.geom)\n"
        "            elif 'GEOMETRY_PRIOR_V1_SPEC' in globals():\n"
        "                prior_model = GeometryPriorModel(GEOMETRY_PRIOR_V1_SPEC)\n"
        "                self._prior_preds = prior_model.predict(self.geom)",
    )

    for target_src_name, src in (("aligned", aligned_src), ("val_pol", val_pol_src)):
        src = src.replace(
            'PRIOR_PATH = REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / "fold_building_train_8.json"',
            "PRIOR_PATH = None",
        )
        src = src.replace(
            'PRIOR_PATH = REPO_ROOT / "research" / "models" / "geometry_prior_v1.json"',
            "PRIOR_PATH = None",
        )
        if target_src_name == "aligned":
            aligned_src = src
        else:
            src = src.replace(
                'VALUE_MODEL_PATH = REPO_ROOT / "research" / "models" / "value_model_fold_b8_r0.json"',
                "VALUE_MODEL_PATH = None",
            )
            src = src.replace(
                'VALUE_MODEL_PATH = REPO_ROOT / "research" / "models" / "value_model_fold_b8_dagger.json"',
                "VALUE_MODEL_PATH = None",
            )
            src = src.replace(
                'VALUE_MODEL_PATH = REPO_ROOT / "research" / "models" / "value_model_v1.json"',
                "VALUE_MODEL_PATH = None",
            )
            val_pol_src = src

    header_md = (
        "# Smart Buildings 2026 — Phase 5–7 (`HBDValueDeployPolicy` v3)\n\n"
        "Bản nộp ngoại tuyến tự khép kín cho cuộc thi **NeurIPS 2026 Smart Buildings**:\n"
        "- **Official 30 (`30` kịch bản × `8,640` bước, `seed=72001`):** MAE-to-0 = **`0.006640`** (giảm **`-87.74%`** so với `pid_water = 0.054141`; `0` bước guarded, `sense_dead = False`, policy TB `6.30 ms/step`).\n"
        "- **Phase 6 OOD Holdout (`8` kịch bản tòa mới `seed >= 500` × `8,640` bước, `seed=73001`, zero tuning):** **`0.007741`** (giảm `-0.34%` so với `hbd = 0.007767`, `-8.09%` trên `phoenix_2`, `-2.70%` trên `minneapolis_4`).\n"
        "- **Phase 5 `dev_full_5` (holdout `building_train_8`):** **`0.008342`** (`denver_6` giảm `-5.86%`, vs HBD gốc `0.008419`).\n\n"
        "### Thành phần ML & Điều khiển (Hướng 3 + Phase 4 + Hướng 1 ADP)\n"
        "1. **Geometry Feature Extractor + Ridge LOBO Prior (Phase 3)**: 23 đặc trưng hình học dự báo thông số nhiệt khởi tạo.\n"
        "2. **2D Flux-Conserving AdaptiveRLSObserver + Risk Margin (Phase 3)**: Thích nghi trực tuyến và bảo toàn độ nhạy `OccupancySense`.\n"
        "3. **Aligned Dispatch + Continuous AHU + Demand HWS (Phase 4)**: Khớp trọng số ToU/carbon/comfort (`>= 30,000 W/K`) và cổng bảo vệ khí hậu đóng băng (`24h OAT EMA >= 273.15 K`).\n"
        "4. **Value-Guided Bellman Control (`EntityMLP` Pure-NumPy, Phase 5)**: Học trực tiếp counterfactual shadow price $\\lambda_z = \\partial V / \\partial T_z$ (`97.9%–98.0%` LOBO/LOWO sign acc) và giải tích điểm vận hành Bellman tối ưu $g^*_{\\text{vg}}$ cho lưu trữ lạnh economizer miễn phí (`outside, supply < 295.5 K`).\n\n"
        "Kế thừa khung **Heat-Balance Dispatch** của `nmindui` ([Nguồn HBD v2, Apache-2.0](https://www.kaggle.com/code/nmindui/smartbuildingbynmindui)).\n"
    )

    data_root_cell = (
        "import json\n"
        "import sys\n"
        "from pathlib import Path\n\n"
        "candidates = [\n"
        "    Path('/kaggle/input/competitions/neurips-2026-smart-buildings'),\n"
        "    Path('/kaggle/input/neurips-2026-smart-buildings'),\n"
        "]\n"
        "for root in (Path('/kaggle/input'), Path('/kaggle/input/competitions')):\n"
        "    if root.exists():\n"
        "        candidates.extend(sorted(p for p in root.iterdir() if p.is_dir()))\n"
        "DATA_ROOT = next((path for path in candidates if (path / 'smart_buildings').exists()), None)\n"
        "if DATA_ROOT is None:\n"
        "    raise FileNotFoundError('Please attach the Smart Buildings competition dataset')\n"
        "sys.path.insert(0, str(DATA_ROOT))\n"
        "sys.path.insert(0, str(DATA_ROOT / 'kaggle_evaluation'))\n"
    )

    prior_cell = (
        "import json\n"
        "# Full 6-building Ridge deployment prior trained via causal semi-implicit thermal ID (Phase 3).\n"
        f"GEOMETRY_PRIOR_V1_SPEC = json.loads({json.dumps(json.dumps(prior_spec, separators=(',', ':')) )})\n"
    )

    value_cell = (
        "import json\n"
        "# Full 6-building pure-NumPy EntityMLP deployment value/shadow-price model (Phase 5).\n"
        f"VALUE_MODEL_V1_SPEC = json.loads({json.dumps(json.dumps(value_spec, separators=(',', ':')) )})\n"
    )

    submission_wrapper_cell = (
        "from kaggle_evaluation import smart_buildings_inference_server\n\n"
        "class SubmissionPolicy(HBDValueDeployPolicy, smart_buildings_inference_server.Policy):\n"
        "    pass\n"
    )

    run_server_cell = (
        "from kaggle_evaluation import smart_buildings_inference_server\n\n"
        "smart_buildings_inference_server.SmartBuildingsInferenceServer(SubmissionPolicy).run(\n"
        "    competition_data_folder=DATA_ROOT.as_posix() + '/'\n"
        ")\n"
    )

    license_md = "## Giấy phép Apache 2.0 của mã HBD\n\n```text\n" + apache_license.strip() + "\n```\n"

    def _md_cell(text: str) -> dict:
        return {"cell_type": "markdown", "metadata": {}, "source": _to_nb_lines(text)}

    def _code_cell(text: str, role: str) -> dict:
        return {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {"tags": [role]},
            "outputs": [],
            "source": _to_nb_lines(text),
        }

    notebook = {
        "cells": [
            _md_cell(header_md),
            _code_cell(data_root_cell, "kaggle_setup"),
            _code_cell("from __future__ import annotations\n\n" + geom_src, "policy_core"),
            _code_cell(prior_cell, "policy_core"),
            _code_cell(value_cell, "policy_core"),
            _code_cell(hbd_src, "policy_core"),
            _code_cell(rls_src, "policy_core"),
            _code_cell(aligned_src, "policy_core"),
            _code_cell(val_feat_src, "policy_core"),
            _code_cell(val_mdl_src, "policy_core"),
            _code_cell(val_pol_src, "policy_core"),
            _code_cell(submission_wrapper_cell, "kaggle_wrapper"),
            _code_cell(run_server_cell, "kaggle_server"),
            _md_cell(license_md),
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.12.0"},
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(notebook, f, indent=1, ensure_ascii=False)
    print(f"Built self-contained notebook: {out_path} ({out_path.stat().st_size} bytes)")
    return out_path


if __name__ == "__main__":
    build_notebook()
