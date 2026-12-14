"""Build a self-contained Kaggle inference notebook for the locked P5 policy."""

from __future__ import annotations

import base64
import hashlib
import json
import sys
import zlib
from pathlib import Path
from typing import Any

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = ROOT / "starter-kit/smart_buildings/baselines"
SELECTED_CONFIG_PATH = ROOT / "configs/controllers/hybrid-p5-v1-selected.yaml"
OUTPUT_DIR = ROOT / "kaggle_submission"
NOTEBOOK_PATH = OUTPUT_DIR / "neurips_2026_smart_buildings_hybrid_p5.ipynb"
SOURCE_FILES = {
    "policy_features.py": SOURCE_ROOT / "policy_features.py",
    "hybrid_policy.py": SOURCE_ROOT / "hybrid_policy.py",
}
SELECTED_CONFIG = {
    "kp": 0.5,
    "ki": 0.02,
    "kd": 0.1,
    "integral_limit": 10.0,
    "zone_damper_full_k": 2.0,
    "reheat_full_k": 2.0,
    "water_reset_full_k": 4.0,
    "aggregation": "mean",
    "reheat_mode": "binary",
    "hysteresis_enabled": True,
    "hysteresis_on_k": 0.25,
    "hysteresis_off_k": 0.1,
    "mode_switch_margin_k": 0.25,
    "predictive_enabled": False,
    "prediction_horizon_steps": 6,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def markdown_cell(source: str) -> dict[str, Any]:
    return {"cell_type": "markdown", "metadata": {}, "source": source.splitlines(keepends=True)}


def code_cell(source: str) -> dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": source.splitlines(keepends=True),
    }


def main() -> None:
    missing = [str(path) for path in SOURCE_FILES.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Thiếu source policy đã chạy P5: " + ", ".join(missing))

    packed_sources = {
        name: base64.b64encode(zlib.compress(path.read_bytes(), level=9)).decode("ascii")
        for name, path in SOURCE_FILES.items()
    }
    packed_source_literal = json.dumps(packed_sources, ensure_ascii=False, indent=2)
    config_literal = repr(SELECTED_CONFIG)

    setup_source = f'''from pathlib import Path
import base64
import sys
import zlib

PACKAGE_ROOT = Path("/kaggle/working")
COMPETITION_DATA_ROOT = Path("/kaggle/input/competitions/neurips-2026-smart-buildings")
BASELINES_DIR = PACKAGE_ROOT / "smart_buildings" / "baselines"
BASELINES_DIR.mkdir(parents=True, exist_ok=True)
SMART_BUILDINGS_DIR = PACKAGE_ROOT / "smart_buildings"
(SMART_BUILDINGS_DIR / "__init__.py").write_text(
    "from pathlib import Path\\n"
    "_official = Path('/kaggle/input/competitions/neurips-2026-smart-buildings/smart_buildings')\\n"
    "if _official.is_dir():\\n"
    "    __path__.append(str(_official))\\n",
    encoding="utf-8",
)
(BASELINES_DIR / "__init__.py").write_text(
    "from pathlib import Path\\n"
    "_official = Path('/kaggle/input/competitions/neurips-2026-smart-buildings/smart_buildings/baselines')\\n"
    "if _official.is_dir():\\n"
    "    __path__.append(str(_official))\\n",
    encoding="utf-8",
)

EMBEDDED_SOURCES = {packed_source_literal}
for filename, compressed_source in EMBEDDED_SOURCES.items():
    payload = zlib.decompress(base64.b64decode(compressed_source))
    (BASELINES_DIR / filename).write_bytes(payload)

if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))
print("Đã giải nén policy HVAC tự chứa vào /kaggle/working.")
'''

    policy_source = f'''import sys
import numpy as np

KAGGLE_EVALUATION_DIR = (
    "/kaggle/input/competitions/neurips-2026-smart-buildings/kaggle_evaluation"
)
if KAGGLE_EVALUATION_DIR not in sys.path:
    sys.path.append(KAGGLE_EVALUATION_DIR)

from smart_buildings.baselines.hybrid_policy import (
    HybridControllerConfig,
    HybridHVACPolicy,
)
from kaggle_evaluation import smart_buildings_inference_server

SELECTED_CONTROLLER_CONFIG = {config_literal}


class CompetitionPolicy(smart_buildings_inference_server.Policy):
    """Adapter cho interface Policy chính thức của cuộc thi."""

    def __init__(self, building_meta_data, action_spec):
        super().__init__(building_meta_data, action_spec)
        self._action_spec = action_spec
        config = HybridControllerConfig(**SELECTED_CONTROLLER_CONFIG)
        self._controller = HybridHVACPolicy(
            building_meta_data=building_meta_data,
            action_spec=action_spec,
            config=config,
        )

    def get_action(self, obs):
        action = self._controller.get_action(obs)
        expected_keys = {{"continuous_action", "discrete_action"}}
        if set(action) != expected_keys:
            raise ValueError(f"Policy trả sai action keys: {{set(action)}}")

        for key in ("continuous_action", "discrete_action"):
            values = np.asarray(action[key])
            spec = self._action_spec[key]
            if values.shape != tuple(spec.shape):
                raise ValueError(
                    f"{{key}} có shape {{values.shape}}, cần {{tuple(spec.shape)}}."
                )
            if not np.all(np.isfinite(values)):
                raise ValueError(f"{{key}} chứa NaN hoặc Inf.")
            if np.any(values < np.asarray(spec.low)) or np.any(
                values > np.asarray(spec.high)
            ):
                raise ValueError(f"{{key}} vượt action bounds của evaluator.")
        return action
'''

    run_source = '''import sys

KAGGLE_EVALUATION_DIR = (
    "/kaggle/input/competitions/neurips-2026-smart-buildings/kaggle_evaluation"
)
COMPETITION_DATA_FOLDER = "/kaggle/input/competitions/neurips-2026-smart-buildings/"
if KAGGLE_EVALUATION_DIR not in sys.path:
    sys.path.append(KAGGLE_EVALUATION_DIR)

from kaggle_evaluation import smart_buildings_inference_server

smart_buildings_inference_server.SmartBuildingsInferenceServer(
    CompetitionPolicy
).run(competition_data_folder=COMPETITION_DATA_FOLDER)
'''

    notebook = {
        "cells": [
            markdown_cell(
                "# NeurIPS 2026 Smart Buildings — HVAC policy\n\n"
                "Notebook này dùng policy hybrid P5 đã khóa cấu hình. Source cần thiết được nhúng trong notebook; runtime không tải code hoặc dữ liệu từ Internet. Kaggle khởi chạy một scenario mẫu khi chạy notebook và dùng lại `get_action` cho các scenario đánh giá."
            ),
            markdown_cell(
                "## 1. Chuẩn bị policy tự chứa\n\n"
                "Hai module policy được nén và nhúng trực tiếp trong notebook, sau đó giải nén vào `/kaggle/working`."
            ),
            code_cell(setup_source),
            markdown_cell(
                "## 2. Adapter và kiểm tra action\n\n"
                "Controller tra metadata runtime để xử lý building có số zone/AHU khác nhau. Adapter kiểm tra shape, giá trị hữu hạn và bounds theo `action_spec` trước khi trả action."
            ),
            code_cell(policy_source),
            markdown_cell(
                "## 3. Chạy Kaggle inference server\n\n"
                "Competition server chọn scenario kiểm tra và gọi policy theo protocol chính thức."
            ),
            code_cell(run_source),
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.12"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    NOTEBOOK_PATH.write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    manifest = {
        "schema_version": 1,
        "notebook": NOTEBOOK_PATH.name,
        "policy_run_id": "hybrid-p5-v1",
        "selected_trial_id": "trial-01-reheat_mode-binary",
        "selected_score": 0.04311,
        "selected_config_sha256": sha256(SELECTED_CONFIG_PATH),
        "config": SELECTED_CONFIG,
        "embedded_sources": {
            name: {"sha256": sha256(path), "bytes": path.stat().st_size}
            for name, path in SOURCE_FILES.items()
        },
        "notebook_sha256": sha256(NOTEBOOK_PATH),
    }
    (OUTPUT_DIR / "policy_source_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Đã tạo notebook: {NOTEBOOK_PATH.relative_to(ROOT)}")
    print(f"SHA-256 notebook: {manifest['notebook_sha256']}")


if __name__ == "__main__":
    main()
