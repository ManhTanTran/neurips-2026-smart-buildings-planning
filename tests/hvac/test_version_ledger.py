"""Đối chiếu sổ với nguồn tĩnh. Không truy vấn tài khoản hay gọi simulator."""

import csv
from copy import deepcopy
import json
import re

import pytest

from hvac.registry import ROOT, read_history
from tools import build_flow, update_versions
from tools.update_v23c_scores import apply_scores
from tools.version_ledger import notebooks, rows_by_id, submission_ids, validate


def read_json(path):
    return json.loads((ROOT / path).read_bytes())


def data(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def test_receipts_and_owner_scores():
    rows = validate(read_history())
    raw = (ROOT / "docs/experiments/kaggle-results.md").read_text("utf-8").split("<!-- simulation:end -->")[1]
    log = {int(ref): float(value) for ref, value in re.findall(
        r"^\| (\d+) \| [^|]+ \| COMPLETE \| ([0-9.]+) \|", raw, re.M
    )}
    for key in ("v3", "v4", "v6", "v6ML", "v8", "v9", "v10", "HL", "P0", "P6_cold", "E4", "Hybrid_P5"):
        kg = rows[key]["kaggle"]
        assert submission_ids(kg)
        assert all(log[ref] == kg["public"] for ref in submission_ids(kg))
    for key in ("v8", "v9", "v10", "P6_cold"):
        assert rows[key]["kaggle"]["sha256"][:12] in raw
    for key in ("v7", "v12", "v15d"):
        assert f"| {key} ·" in raw
        assert f"{rows[key]['kaggle']['public']:.5f}" in next(l for l in raw.splitlines() if l.startswith(f"| {key} ·"))
    assert rows["v23c"]["kaggle"]["public"] == read_json("reports/tracks/t6.json")["kaggle"]["public"]
    for key, score in (("S22", .00937), ("S23b", .00938), ("S24", .00937)):
        assert rows[key]["kaggle"]["public"] == score
    main = rows["v23c_t11"]["kaggle"]
    assert (main["submission_id"], main["public"], main["status"]) == (59840485, .00934, "COMPLETE")
    assert rows["P6_hbd"]["kaggle"]["public"] != rows["P6_cold"]["kaggle"]["public"]


def test_scores_confirmed_by_owner_without_ids():
    history = read_history()
    rows = validate(history)
    public = "\n".join(update_versions.results(history)).split("<details>", 1)[0]
    for key, notebook in (("t12_p1", "t12_p1_v23c"), ("v23d_t11", "t11_v23d_1p5k")):
        kg = rows[key]["kaggle"]
        assert (kg["status"], kg["public"]) == ("COMPLETE", 0.00936)
        assert not submission_ids(kg)
        assert notebook in kg["evidence"] and "ảnh Kaggle" in kg["evidence"]
        line, = [line for line in public.splitlines() if notebook + ".ipynb" in line]
        assert "| 0.00936 |" in line and line.endswith("| — |")


def test_unknown_file_and_pending_scores():
    rows = validate(read_history())
    for key, ref in (("v23d", 59853340), ("v23c_A", 59854779), ("v23c_D1", 59847507), ("early15", 59849789)):
        assert rows[key]["kaggle"]["submission_id"] == ref
    h2 = rows["v23d"]
    assert h2["kaggle"]["notebook"] is None
    assert h2["kaggle"]["notebook_status"] == "chưa xác định"
    assert len({p["sha256"] for p in h2["references"]}) == 2
    for row in rows.values():
        if row["kaggle"]["status"] == "PENDING":
            assert row["kaggle"]["public"] is None


def test_inventory_and_aliases():
    history = read_history()
    files = {item["notebook"] for row in validate(history).values() for item, _ in notebooks(row)}
    actual = {p.relative_to(ROOT).as_posix() for p in (ROOT / "kaggle_submission").rglob("*.ipynb")
              if ".ipynb_checkpoints" not in p.parts}
    assert {p for p in files if p.startswith("kaggle_submission/")} == actual
    rows = rows_by_id(history)
    for key in ("21", "22", "24"):
        assert rows["v" + key]["aliases"][0].endswith(rows["v" + key]["folder"])
        assert rows["S" + key]["kaggle"]["notebook"].endswith(f"/v{key}_submission.ipynb")
    external = read_json("reports/refactor/dot2_sha256.json")["external_sha256"]["W01"]
    for r in rows.values():
        kg = r["kaggle"]
        if "external" in kg:
            assert kg["external_sha256"] == external[kg["external"].removeprefix("W01/")]


def test_train_dev_and_holdout():
    rows = rows_by_id(read_history())
    train = read_json("reports/tracks/t6.json")["results_from"]["best_complete_raw_train_candidate"]
    assert rows["v23c"]["train"]["mean"] == train["score"]
    for item in data("reports/v23c/t6/xep_hang.csv"):
        key = "v23c_" + ("D1" if item["Task"] == "D" else item["Task"])
        assert rows[key]["train"]["mean"] == float(item["Ứng viên"])
        assert rows["v23c"]["train_ah"]["mean"] == float(item["v23c"])
    for item in data("reports/v23c/dev14/ket_qua.csv"):
        if item["Nền"] == "v23c":
            assert rows["v23c"]["dev"]["mean"] == float(item["Điểm nền"])
            dev = rows["v23c_" + item["Phương án"]]["dev"]
            assert dev["mean"] == float(item["Điểm mới"])
            assert dev["delta_vs_parent_pct"] == float(item["Δ %"])
    k2 = read_json("reports/tracks/t10_k2p2t11.json")
    for key, code in (("v6", "v6"), ("v23d", "H2"), ("v23d_t11", "T11")):
        result = rows[key]["holdout"]
        assert result["mean"] == k2["averages"]["all"][code]["score"]
        assert (result["cases"], result["days"]) == (11, 7)
        if code != "v6":
            assert result["criteria_passed"] == sum(k2["scores"][code]["tests"].values()) == 5
    trial = rows["v23d_t11"]["holdout"]
    assert trial["delta_vs_v23d_pct"] == -100 * k2["gain_vs_h2"]
    assert rows["v6_t11"]["recovery"]["days"] == 10


def test_flow_uses_exact_ids():
    history = read_history()
    _, nodes = build_flow.read(history)
    assert [n["id"] for n in nodes if n["trang_thai"] == "nen"] == [history["main_policy"]]
    by_id = {n["id"]: n for n in nodes}
    assert by_id["T10"]["cha"] == "v6" and "v23c" in by_id["T10"]["bo_sung"]
    assert by_id["v7"]["cha"] == "v4" and "v6" in by_id["v7"]["bo_sung"]
    assert "so với v4" in by_id["v6"]["local"]
    for key, row in rows_by_id(history).items():
        if row["kaggle"]["status"] == "PENDING":
            assert by_id[key]["kaggle"] is None and by_id[key]["status"] == "PENDING"
    source = read_json("docs/experiments/flow.json")
    source["thi_nghiem"][0]["kaggle"] = 0.01
    with pytest.raises(ValueError, match="tham chiếu"):
        build_flow.read(history, source)


@pytest.mark.parametrize("bad", [
    {"public": 0.01, "status": "PENDING"}, {"status": "COMPLETE", "public": None},
    {"sha256": "0" * 64}, {"submission_id": 59833911},
])
def test_reject_invalid_ledger(bad):
    h = read_history()
    rows_by_id(h)["v23c_A"]["kaggle"].update(bad)
    with pytest.raises(ValueError):
        validate(h)


def test_score_import_offline():
    h = read_history()
    rows = rows_by_id(h)
    # Dùng mã bài giả và chỉ dựng bảng trong bộ nhớ.
    for name, ref in (("A", 101), ("D1", 102)):
        rows["v23c_" + name]["kaggle"].update(submission_id=ref, public=None, status="PENDING")
    previous = deepcopy(h)
    header = "ref,status,publicScore\n"
    first = "101,COMPLETE,0.12345\n"
    second = "102,PENDING,\n"
    for invalid in (first, first + second + first, first + "102,PENDING,0.1\n", first + "102,COMPLETE,nan\n"):
        with pytest.raises(ValueError):
            apply_scores(h, header + invalid)
        assert h == previous
    apply_scores(h, header + "999,COMPLETE,0.11111\n" + second + first)
    docs = update_versions.documents(h)
    for path in ("README.md", "docs/VERSIONS.md", "docs/FLOW.md", "kaggle_submission/README.md",
                 "docs/experiments/kaggle-results.md", "reports/v23c/kaggle.csv"):
        assert "0.12345" in docs[ROOT / path] and "0.11111" not in docs[ROOT / path]
    with pytest.raises(ValueError):
        apply_scores(h, header + "101,PENDING,\n" + second)


def test_new_score_does_not_replace_primary():
    h = read_history()
    rows = rows_by_id(h)
    main = h["main_policy"]
    kg = rows["v23c_D1"]["kaggle"]
    kg.update(status="COMPLETE", public=0.00888, submission_id=102)
    output = update_versions.documents(h)
    assert h["main_policy"] == main
    for name in ("README.md", "docs/FLOW.md"):
        text = output[ROOT / name]
        assert "0.00888** là điểm tốt nhất" in text
        assert f"Bản chính là {rows[main]['change']}" in text


def test_results_sort_scores_and_resolve_links():
    history = read_history()
    rows = rows_by_id(history)
    rows["v23c_A"]["kaggle"].update(status="PENDING", public=None)
    rows["v23c_D1"]["kaggle"].update(status="COMPLETE", public=0.00888)
    for root in (".", "docs"):
        text = "\n".join(update_versions.results(history, root))
        public, rest = text.split("<details>", 1)
        assert public.index("D1.ipynb") < public.index("t11_v23c_1p5k.ipynb")
        assert "A.ipynb" not in public and "A.ipynb" in rest
        assert "Điểm K2" not in public and "Điểm K2" in rest
        for target in re.findall(r"\]\(([^)]+)\)", text):
            assert (ROOT / root / target).is_file(), target


def test_documents_current(monkeypatch):
    def no_write(*args, **kwargs):
        pytest.fail("Chế độ kiểm tra không được ghi tệp.")
    monkeypatch.setattr(update_versions, "write_atomic", no_write)
    h = read_history()
    update_versions.render(h, check=True)
    rows_by_id(h)["v23c"]["change"] += " (thử lệch)"
    with pytest.raises(ValueError, match="đồng bộ"):
        update_versions.render(h, check=True)
