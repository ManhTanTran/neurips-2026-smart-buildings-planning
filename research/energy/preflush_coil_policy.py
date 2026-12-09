"""Nạp đúng mã P đã nộp và ghép với công thức 4C trên nền CMA."""

import ast
from hashlib import sha256
import inspect
import json
from pathlib import Path

from hvac.policies.v8_coil_hot_water.policy import V8Policy
from research.energy.run_coil_hot_water_pilot import ROOT, notebook_policy


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def source(cell):
    return "".join(cell["source"])


def load_arms(manifest, preflush):
    books = {label: ROOT / details["path"] for label, details in manifest["artifacts"].items()}
    books["P"] = preflush
    for label, path in books.items():
        if digest(path) != manifest["artifacts"][label]["sha256"]:
            raise ValueError(f"SHA-256 notebook {label} lệch bản đã khóa.")

    preflush_book = json.loads(preflush.read_text(encoding="utf-8"))
    reference = notebook_policy(preflush)
    wrapper = next(cell for cell in preflush_book["cells"]
                   if "preflush_wrapper" in cell["metadata"].get("tags", ()))
    mixins = reference.__bases__[:-1]
    wrapper_ast = ast.parse(source(wrapper))
    if len(mixins) != 2 or [base.id for base in wrapper_ast.body[-1].bases[:-1]] != [
            cls.__name__ for cls in mixins]:
        raise ValueError("Cấu trúc notebook P khác hiện vật đã khóa.")

    water_reference = notebook_policy(books["W"])
    water_cell = next(cell for cell in json.loads(books["W"].read_text(encoding="utf-8"))["cells"]
                      if "class V8Policy(" in source(cell))
    submitted_water = next(node for node in ast.parse(source(water_cell)).body
                           if isinstance(node, ast.ClassDef) and node.name == "V8Policy")
    local_water = ast.parse(inspect.getsource(V8Policy)).body[0]
    if ast.dump(submitted_water) != ast.dump(local_water):
        raise ValueError("Công thức 4C Python lệch mã trong notebook đã nộp.")

    class PWPolicy(*mixins, V8Policy):
        """Giữ nguyên quy tắc preflush và áp dụng 4C cho tải của lệnh cuối."""

        def __init__(self, meta, spec, use_p=True, use_w=True):
            self.PREFLUSH_ENABLED = use_p
            self.USE_COIL_HOT_WATER = use_w
            super().__init__(meta, spec)

    return {"A": notebook_policy(books["A"]), "P": reference, "W": water_reference}, PWPolicy
