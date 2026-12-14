"""Đóng gói một phiên bản HVAC và đối chiếu lệnh với policy Python."""

import argparse
import ast
from importlib.util import resolve_name
import json
from sys import stdlib_module_names

from hvac.registry import ROOT, policy_type, version


def notebook_path(version_id):
    row = version(version_id)
    # Tách đầu ra dựng lại khỏi các notebook gốc đã khóa, kể cả khi trùng tên.
    if row.get("notebook_locked"):
        return ROOT / "experiments/hvac/notebooks" / f"{row['folder']}.ipynb"
    return ROOT / "kaggle_submission" / f"{row['folder']}.ipynb"


def source_cells(entry):
    """Xếp module theo phụ thuộc; để tên Python liên kết trực tiếp giữa các ô."""
    cells = {}
    active = set()

    def visit(module):
        if module in cells:
            return
        if module in active:
            raise ValueError(f"Vòng lặp import khi đóng gói {module}.")
        active.add(module)
        path = ROOT.joinpath(*module.split("."))
        path = path / "__init__.py" if path.is_dir() else path.with_suffix(".py")
        source = path.read_text(encoding="utf-8")
        lines = source.splitlines(keepends=True)
        for node in ast.parse(source).body:
            if not isinstance(node, ast.ImportFrom):
                continue
            dependency = node.module
            if node.level:
                dependency = resolve_name("." * node.level + (dependency or ""), module.rpartition(".")[0])
            if dependency == "hvac" or (dependency and dependency.startswith("hvac.")):
                if any(alias.asname or alias.name == "*" for alias in node.names):
                    raise ValueError(f"Import nội bộ cần nêu rõ tên gốc khi đóng gói: {path}.")
                visit(dependency)
                lines[node.lineno - 1:node.end_lineno] = [""] * (node.end_lineno - node.lineno + 1)
        bundled = "".join(lines)
        validate_imports(bundled, {"collections", "math", "re", "numpy"})
        cells[module] = bundled
        active.remove(module)

    visit(entry)
    return cells


def validate_imports(source, allowed):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [entry.name for entry in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module] if node.module and not node.level else [""]
        else:
            continue
        for name in names:
            if name.split(".")[0] not in allowed:
                raise ValueError(f"Import ngoài danh sách khi đóng gói: {name!r}.")


def make_notebook(version_id):
    from research.energy import package

    row = version(version_id)
    reference = policy_type(version_id)
    book = package.make_notebook("hbd", policy_type("v0"))
    intro, setup, _, _, serve, license_cell = book["cells"]
    attribution = "".join(intro["source"]).split("\n\n")[-1]
    if row.get("notebook_locked"):
        attribution += ("\n\nHBD của nmindui theo Apache 2.0. Giấy phép notebook của "
                        "une-vie-à-viber CHƯA XÁC MINH. Không công khai trước khi làm rõ.")
    heading = f"# Smart Buildings 2026 — {row['folder']}\n\n{row['change']}.\n\n{attribution}\n"
    intro["source"] = heading.splitlines(keepends=True)
    entry = ("from kaggle_evaluation import smart_buildings_inference_server\n\n\n"
             f"class SubmissionPolicy({reference.__name__}, smart_buildings_inference_server.Policy):\n"
             "    pass\n")
    modules = source_cells(reference.__module__)
    book["cells"] = [intro, setup, *(package.code_cell(source) for source in modules.values()),
                     package.code_cell(entry), serve, license_cell]
    for cell in book["cells"]:
        if cell["cell_type"] == "code":
            validate_imports("".join(cell["source"]), stdlib_module_names | {"numpy", "kaggle_evaluation"})
    return book


def _code_cell(source):
    compile(source, "policy", "exec")
    return dict(cell_type="code", source=source.splitlines(keepends=True),
                execution_count=None, metadata={}, outputs=[])


def _extend(base, heading, sources):
    """Chèn ngay trước ô phục vụ và giữ nguyên mọi ô giấy phép phía sau."""
    intro, *cells = base["cells"]
    serve = max(i for i, cell in enumerate(cells) if cell["cell_type"] == "code")
    cells[serve:serve] = [_code_cell(source) for source in sources]
    for cell in cells:
        if cell["cell_type"] == "code":
            validate_imports("".join(cell["source"]), stdlib_module_names | {"numpy", "kaggle_evaluation"})
    return {**base, "cells": [{**intro, "source": heading.splitlines(keepends=True)}, *cells]}


def extend_module(book, mixin_module, mixin_name, title, description):
    """T1 chèn cả mô-đun mixin vào nền."""
    from copy import deepcopy
    from inspect import getsource

    attribution = "".join(book["cells"][0]["source"])
    heading = (f"# Smart Buildings 2026 · {title}\n\n{description}\n\n"
               "## Notebook nền và nguồn gốc\n\n" + attribution)
    entry = f"\n\nclass SubmissionPolicy({mixin_name}, SubmissionPolicy):\n    pass\n"
    return _extend(deepcopy(book), heading, [getsource(mixin_module) + entry])


def extend_policy(base, policy_path, policy_name, heading):
    """Nhúng một lớp Python lên notebook nền và giữ nguyên các ô chạy của nền."""
    source = policy_path.read_text(encoding="utf-8")
    lines = source.splitlines(keepends=True)
    internal = [node for node in ast.parse(source).body if isinstance(node, ast.ImportFrom) and node.level]
    if (len(internal) != 1 or len(internal[0].names) != 1 or internal[0].names[0].asname is not None):
        raise ValueError("Lớp mở rộng phải có đúng một import nội bộ để nhận lớp nền.")
    base_import = internal[0]
    lines[base_import.lineno - 1:base_import.end_lineno] = [
        f"{base_import.names[0].name} = SubmissionPolicy\n"
    ]
    extension = "".join(lines) + f"\n\nclass SubmissionPolicy({policy_name}):\n    pass\n"
    compile(extension, str(policy_path), "exec")
    return _extend(base, heading, [extension])


def extend_component(base, component, version_id, description):
    """Đóng gói một mixin bên trên lớp SubmissionPolicy của notebook nền."""
    cells = base["cells"]
    last_code = max(i for i, cell in enumerate(cells) if cell["cell_type"] == "code")
    if cells[0]["cell_type"] != "markdown" or "InferenceServer(SubmissionPolicy)" not in "".join(cells[last_code]["source"]):
        raise ValueError("Notebook nền thiếu phần giới thiệu hoặc điểm gọi SubmissionPolicy.")
    heading = (f"# Smart Buildings 2026 · {version_id}\n\n{description}\n\n"
               + "".join(cells[0]["source"]))
    entry = ("BaseV6RulePolicy = SubmissionPolicy\n\n\n"
             f"class SubmissionPolicy({component.__name__}, BaseV6RulePolicy):\n"
             "    pass\n")
    modules = source_cells(component.__module__)
    return _extend(base, heading, [*modules.values(), entry])


def build(version_id):
    from research.energy.study import file_sha
    from research.occupancy.benchmark_p0 import write_json
    from .parity import notebook_policy, p2_samples, verify_actions
    from .update_versions import update

    book = make_notebook(version_id)
    reference = policy_type(version_id)
    sample = p2_samples()[1]
    candidates = {version_id: notebook_policy(book)}
    if version_id in {"v0", "v3"}:
        previous = "energy-hbd.ipynb" if version_id == "v0" else "energy-hbd-cma.ipynb"
        old_book = json.loads((ROOT / "kaggle_submission" / previous).read_text(encoding="utf-8"))
        candidates[previous] = notebook_policy(old_book)
    checked = verify_actions(reference, candidates, sample)
    path = notebook_path(version_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, book)
    checked.update(notebook=path.relative_to(ROOT).as_posix(), sha256=file_sha(path), ok=True,
                   against=[f"policy Python {version_id}", *(name for name in candidates if name != version_id)])
    write_json(ROOT / "experiments/hvac/notebooks" / f"{version_id}.json", checked)
    update(version_id, {"packaged": checked})
    print(f"{version_id} khớp {checked['steps']} bước trên {checked['building']}/{checked['weather']} "
          f"({checked['rooms']} phòng). SHA-256 {checked['sha256']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("versions", nargs="+", metavar="PHIÊN_BẢN")
    args = parser.parse_args()
    for version_id in args.versions:
        build(version_id)


if __name__ == "__main__":
    main()
