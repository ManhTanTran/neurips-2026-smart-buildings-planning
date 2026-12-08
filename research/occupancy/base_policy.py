"""Nạp các controller P0 từ nguồn Hot Loop đã khóa."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
NOTEBOOK = ROOT / "Tham_khao/smart-buildings-hot-loop-full-nov14.ipynb"
HOT_LOOP_SHA256 = "eb3530ffb88603428689bb2b78b0c87bb0d83f63f2aefe317d4bda1473eaead2"
COLD_TANK_SOURCE = '''class ColdTankPolicy(SmoothRefinedRecoveryPolicy):
    HOLD_STEPS = 24
    COAST_AFTER_EXPIRY = False
    MIN_HEATING_TARGET_K = 310.0
'''


def notebook_source():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    source = "".join(notebook["cells"][2]["source"])
    if hashlib.sha256(source.encode("utf-8")).hexdigest() != HOT_LOOP_SHA256:
        raise ValueError("Sai phiên bản mã nguồn Hot Loop gốc.")
    return notebook, source


_, _source = notebook_source()
exec(compile(_source, str(NOTEBOOK), "exec"))
exec(compile(COLD_TANK_SOURCE, __file__, "exec"))
del _, _source
