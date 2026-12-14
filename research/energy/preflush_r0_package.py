"""Trích riêng hình học, bộ quan sát, đặc trưng và trọng số R0 từ commit đã khóa."""

import ast
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from research.energy.build_preflush_notebooks import ROOT


REVISION = "b2598ab"


def reference_bytes(path):
    return subprocess.check_output(["git", "show", f"{REVISION}:{path}"], cwd=ROOT)


def reference(path):
    return reference_bytes(path).decode("utf-8")


def declaration(path, name):
    source = reference(path)
    node = next(node for node in ast.parse(source).body if getattr(node, "name", None) == name)
    return ast.get_source_segment(source, node)


def cells():
    sources = (
        ("research/models/geometry_prior_v1.json", "PREFLUSH_GEOMETRY_PRIOR"),
        ("research/models/value_model_v1.json", "PREFLUSH_VALUE_MODEL"),
    )
    for path, name in sources:
        raw = reference_bytes(path)
        payload = json.dumps(json.loads(raw), separators=(",", ":"))
        yield (f"# Nguồn {REVISION}:{path}\n# SHA-256 {sha256(raw).hexdigest()}\n"
               f"import json\n\n{name} = json.loads({payload!r})\n", "trong_so_r0")

    geometry = "research/features/geometry.py"
    yield (f"# Nguồn {REVISION}:{geometry}\n"
           + reference(geometry).replace("from __future__ import annotations\n", ""), "hinh_hoc_r0")
    rls = "research/policies/hbd_rls_policy.py"
    yield (f"# Nguồn {REVISION}:{rls}\n" + declaration(rls, "AdaptiveRLSObserver") + "\n", "quan_sat_r0")
    aligned = "research/policies/hbd_aligned_policy.py"
    features = "research/value/features.py"
    yield (f"# Nguồn {REVISION}:{aligned}\n" + declaration(aligned, "AlignedCostModel") + "\n\n"
           f"# Nguồn {REVISION}:{features}\n"
           + "VALUE_FEATURE_NAMES:" + reference(features).split("VALUE_FEATURE_NAMES:", 1)[1],
           "dac_trung_r0")
    yield Path(__file__).with_name("preflush_r0.py").read_text(encoding="utf-8"), "preflush_decision"
