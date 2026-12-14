"""Lập hồ sơ phiên bản notebook Kaggle từ JSON tải qua API."""

import argparse
import ast
import hashlib
import json
import sys
from pathlib import Path


def describe(path: Path) -> dict:
    response = json.loads(path.read_bytes())
    meta = response["metadata"]
    source = response["blob"]["sourceNullable"]
    notebook = json.loads(source)
    code_cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    for cell in code_cells:
        cell_source = "".join(cell["source"])
        # Notebook magic is handled by IPython. Source is never executed here.
        if not any(line.lstrip().startswith(("!", "%")) for line in cell_source.splitlines()):
            ast.parse(cell_source)
    return {
        "ref": meta["ref"],
        "version": meta["currentVersionNumber"],
        "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "internet_enabled_at_last_version": meta.get("enableInternet"),
        "gpu_enabled_at_last_version": meta.get("enableGpu"),
        "dataset_sources": meta.get("datasetDataSources", []),
        "license_declared_in_metadata": notebook.get("metadata", {}).get("license") or meta.get("license"),
        "cells": len(notebook["cells"]),
        "code_cells": len(code_cells),
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = [describe(path) for path in sorted(args.inputs.glob("*.json"))]
    if not rows or len({(r["ref"], r["version"]) for r in rows}) != len(rows):
        parser.error("Thiếu notebook hoặc trùng định danh và phiên bản.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Đã lưu phiên bản và SHA-256 của {len(rows)} notebook.")


if __name__ == "__main__":
    main()
