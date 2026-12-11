"""Đóng gói một phiên bản HVAC và đối chiếu lệnh với policy Python."""

import argparse
import ast
from importlib.util import resolve_name
import json
from sys import stdlib_module_names

from hvac.registry import ROOT, policy_type, version


def notebook_path(version_id):
    return ROOT / "kaggle_submission" / f"{version(version_id)['folder']}.ipynb"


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
        validate_imports(bundled, {"math", "re", "numpy"})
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


def extend_notebook(book, mixin_module, mixin_name, title, description):
    """Thêm một lớp vào notebook nền, giữ nguyên các ô nguồn và giấy phép."""
    from copy import deepcopy
    from inspect import getsource

    book = deepcopy(book)
    attribution = "".join(book["cells"][0]["source"])
    book["cells"][0]["source"] = (
        f"# Smart Buildings 2026 · {title}\n\n{description}\n\n"
        "## Notebook nền và nguồn gốc\n\n" + attribution
    ).splitlines(keepends=True)
    entry = f"\n\nclass SubmissionPolicy({mixin_name}, SubmissionPolicy):\n    pass\n"
    source = getsource(mixin_module) + entry
    validate_imports(source, stdlib_module_names | {"numpy", "kaggle_evaluation"})
    serve = max(i for i, cell in enumerate(book["cells"]) if cell["cell_type"] == "code")
    book["cells"].insert(serve, {"cell_type": "code", "source": source.splitlines(keepends=True),
                                "execution_count": None, "metadata": {}, "outputs": []})
    for cell in book["cells"]:
        if cell["cell_type"] == "code":
            validate_imports("".join(cell["source"]), stdlib_module_names | {"numpy", "kaggle_evaluation"})
    return book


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
