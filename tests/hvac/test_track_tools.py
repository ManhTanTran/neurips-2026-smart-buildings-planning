"""Kiểm chứng định dạng checkpoint và các cách bổ sung ô vào notebook nền."""
import json
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import pytest

from hvac.policies.v11_pulse_coast import policy
from hvac.policies.v15d_rls.component import GeometryRLSControl
from hvac.registry import ROOT
from research.checkpoints import checkpoints
from tools import build_notebook


@pytest.mark.parametrize("track,stem", [
    ("t8", "t8"), ("t9", "t9_k1"), ("t11", "t11"), ("t13", "t13_k1"),
])
def test_checkpoint(tmp_path, track, stem):
    save, restore = checkpoints(track)
    run = tmp_path / "run"
    run.mkdir()
    for name in ["a.json", "b.npz", "c.tmp.json", "d.csv"]:
        (run / name).write_bytes(b"{}")
    save(run, tmp_path, "abc")
    path = tmp_path / f"{stem}_checkpoint.zip"
    expected = {"a.json", "c.tmp.json"} if track == "t11" else {"a.json", "b.npz"}
    with ZipFile(path) as archive:
        header = json.loads(archive.read(f"{stem}_checkpoint_manifest.json"))
        assert set(header["files"]) == expected
        assert archive.getinfo("a.json").compress_type == (ZIP_DEFLATED if track == "t11" else ZIP_STORED)
    with pytest.raises(ValueError):
        restore(path, tmp_path / "wrong", "other")
    restore(path, tmp_path / "ok", "abc")
    assert {p.name: p.read_bytes() for p in (tmp_path / "ok").iterdir()} == dict.fromkeys(expected, b"{}")


def test_extensions():
    book = json.loads((ROOT / "kaggle_submission/v6_rule.ipynb").read_bytes())
    before = json.dumps(book)
    module = build_notebook.extend_module(book, policy, "PulseCoast", "T1", "Thử nghiệm")
    assert "class SubmissionPolicy(PulseCoast, SubmissionPolicy)" in "".join(module["cells"][-3]["source"])
    for result, original in [
        (build_notebook.extend_policy(book, ROOT / "hvac/policies/v12_per_ahu_preheat/policy.py",
                                      "V12Policy", "T2"), "v12_per_ahu_preheat"),
        (build_notebook.extend_component(book, GeometryRLSControl, "v15d", "T5"), "v15d"),
    ]:
        locked = json.loads((ROOT / f"kaggle_submission/{original}.ipynb").read_bytes())
        assert [c["source"] for c in result["cells"] if c["cell_type"] == "code"] == [
            c["source"] for c in locked["cells"] if c["cell_type"] == "code"
        ]
    assert json.dumps(book) == before


@pytest.mark.parametrize("track,template", [
    ("t8", "t8_weekend_flush_kaggle"), ("t9", "t9_k1"),
    ("t11_lookahead", "t11_lookahead"), ("t13", "t13_k1"),
])
def test_session_copy(tmp_path, track, template):
    from hashlib import sha256
    from tools.track_bundle import write_session

    book = ROOT / "notebooks" / (template + ".ipynb")
    original = book.read_bytes()
    module = f"research.{track}.{track.split('_')[0]}_session"
    result = write_session(book, tmp_path / "input.zip", "0" * 64, b"{}", module)
    cells = json.loads(result.read_bytes())["cells"]
    setup = "".join(cells[1]["source"])
    assert "0" * 64 in setup and sha256(b"{}").hexdigest() in setup
    assert module in result.read_text("utf8")
    assert ROOT.joinpath(*module.split(".")).with_suffix(".py").is_file()
    for cell in cells:
        if cell["cell_type"] == "code":
            compile("".join(cell["source"]), template, "exec")
    with pytest.raises(ValueError):
        write_session(book, book.with_suffix(".zip"), "0" * 64, b"{}", module)
    assert book.read_bytes() == original
