"""Build self-contained offline Kaggle v2 submission notebook (kaggle_submission/hbd-aligned-v2.ipynb).

Combines:
- Apache-2.0 HBD baseline (research/baselines/hbd_policy.py + LICENSE_HBD_APACHE2.txt)
- Geometry feature extractor (research/features/geometry.py)
- Full 6-building Ridge deployment prior (research/models/geometry_prior_v1.json)
- 2D Flux-Conserving AdaptiveRLSObserver & HBDRLSRiskPolicy (research/policies/hbd_rls_policy.py)
- Phase 4 AlignedCostModel & HBDAlignedDeployPolicy (research/policies/hbd_aligned_policy.py)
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


def build_notebook(
    out_path: Path = REPO_ROOT / "experiments" / "notebooks" / "hbd-aligned-v2.ipynb",
) -> Path:
    """Assemble and serialize the self-contained Phase 4 Kaggle v2 notebook."""
    prior_path = REPO_ROOT / "research" / "models" / "geometry_prior_v1.json"
    with prior_path.open("r", encoding="utf-8") as f:
        prior_spec = json.load(f)

    geom_src = _strip_local_imports((REPO_ROOT / "research" / "features" / "geometry.py").read_text(encoding="utf-8"))
    hbd_src = _strip_local_imports((REPO_ROOT / "research" / "baselines" / "hbd_policy.py").read_text(encoding="utf-8"))
    rls_src = _strip_local_imports((REPO_ROOT / "research" / "policies" / "hbd_rls_policy.py").read_text(encoding="utf-8"))
    aligned_src = _strip_local_imports(
        (REPO_ROOT / "research" / "policies" / "hbd_aligned_policy.py").read_text(encoding="utf-8")
    )
    apache_license = (REPO_ROOT / "research" / "baselines" / "LICENSE_HBD_APACHE2.txt").read_text(encoding="utf-8")

    # Patch PRIOR_PATH defaults so standalone execution resolves embedded GEOMETRY_PRIOR_V1_SPEC.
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

    aligned_src = aligned_src.replace(
        'PRIOR_PATH = REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / "fold_building_train_8.json"',
        "PRIOR_PATH = None",
    )
    aligned_src = aligned_src.replace(
        'PRIOR_PATH = REPO_ROOT / "research" / "models" / "geometry_prior_v1.json"',
        "PRIOR_PATH = None",
    )

    header_md = (
        "# Smart Buildings 2026 — Phase 4 (`HBDAlignedDeployPolicy` v2)\n\n"
        "Bản nộp ngoại tuyến tự khép kín cho cuộc thi **NeurIPS 2026 Smart Buildings** "
        "(`dev_full_5` MAE-to-0 = `0.008376`, cải thiện từ Phase 3 `0.008384` và HBD gốc `0.008419`).\n\n"
        "### Thành phần ML & Điều khiển (Phase 3 + Phase 4 Aligned Dispatch)\n"
        "1. **Geometry Feature Extractor + Ridge LOBO Prior (Phase 3)**: Trích xuất 23 đặc trưng hình học và dự báo thông số nhiệt khởi tạo.\n"
        "2. **2D Flux-Conserving AdaptiveRLSObserver + Risk Margin (Phase 3)**: Thích nghi trực tuyến hệ số vỏ bao/liên phòng với bảo toàn thông lượng & biên rủi ro `0.035 + 1.645 * sigma_z`.\n"
        "3. **Aligned Cost Weights (Phase 4A)**: Căn chỉnh trọng số điện năng theo biểu giá ToU + hệ số carbon (`C_ELECTRICITY_PER_AHU = 80,000`), và trọng số comfort trên từng người (`>= 30,000 W/K` floor) kết hợp đuôi bậc hai (`> 5 K`).\n"
        "4. **Continuous Water-Flow Dispatch & Demand HWS (Phase 4B + 4C)**: Tinh chỉnh áp suất/nhu cầu liên tục bảo toàn tổng công suất bơm-quạt và điều khiển nồi hơi theo nhu cầu có cổng bảo vệ khí hậu đóng băng (`24h OAT EMA >= 273.15 K`).\n\n"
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

    submission_wrapper_cell = (
        "from kaggle_evaluation import smart_buildings_inference_server\n\n"
        "class SubmissionPolicy(HBDAlignedDeployPolicy, smart_buildings_inference_server.Policy):\n"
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
            _code_cell(hbd_src, "policy_core"),
            _code_cell(rls_src, "policy_core"),
            _code_cell(aligned_src, "policy_core"),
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
