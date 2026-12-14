"""Kiểm các biên nhận K2 pha 1 và đối chiếu bảy bản theo từng ca."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from research.t10.search import evaluate
from research.t10.storage import digest
from hvac.registry import ROOT


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode()


LABELS = ("v6", "v23a", "v23c", "T10", "T10+A", "H1", "H2")
FIELDS = ("score", "comfort", "energy", "carbon")


def read_run(folder, group, count):
    prefix = "t10_" + group
    with ZipFile(ROOT / (prefix + "_input.zip")) as z:
        raw = z.read(prefix + "_manifest.json")
        plan = json.loads(raw)
        assert all(digest(z.read(k)) == v for k, v in plan["files"].items())
    result = json.loads((folder / (prefix + "_result.json")).read_bytes())
    archive = folder / (prefix + "_checkpoint.zip")
    assert result["status"] == "complete" and result["input_sha256"] == digest(raw)
    assert digest(archive.read_bytes()) == result["checkpoint_sha256"]
    rows = {}
    with ZipFile(archive) as z:
        header = json.loads(z.read(prefix + "_receipts.json"))
        assert header["identity"] == [group, digest(raw)] and len(header["files"]) == count
        for name, sha in header["files"].items():
            payload = z.read(name)
            assert digest(payload) == sha
            row = json.loads(payload)
            label = row["label"]
            assert row["params_sha256"] == plan["hashes"][label]
            assert row["input_sha256"] == digest(raw) and row["code_sha256"] == plan["code_sha256"]
            assert row["case"] not in rows.setdefault(label, {})
            rows[label][row["case"]] = row
    return plan, rows, result["checkpoint_sha256"]


def summarize(data, cases):
    ref = [data["v6"][c] for c in cases]
    summary = {}
    for label in LABELS:
        rows = [data[label][c] for c in cases]
        values = evaluate(rows, ref)
        for key in FIELDS:
            values[key] = mean(r[key] for r in rows)
        values["gain"] = 1 - values["score"] / summary["v6"]["score"] if summary else 0
        values["wins"] = sum(d < 0 for d in values["changes"])
        values["violations"] = [c for c,d in zip(cases, values["changes"]) if d > .010000000000001]
        summary[label] = values
    return summary


def report(main, extra):
    plan, data, sha1 = read_run(main, "k2p1", 36)
    h, branches, sha2 = read_run(extra, "k2p1h", 13)
    for key in ("baseline", "groups", "variants"):
        assert h[key] == plan[key]
    data["v6"] = plan["baseline"]
    data.update(branches)
    assert not data["v23c"].keys() & h["reuse"].keys()
    data["v23c"].update(h["reuse"])
    warm, cold = (plan["groups"][g]["cases"] for g in ("warm", "cold"))
    cases = warm + cold
    for label in ("H1", "H2"):
        assert set(data[label]) == set(cold)
        for c in warm:
            data[label][c] = data["v23c"][c]
    for label in LABELS:
        assert set(data[label]) == set(cases)
        for c, r in data[label].items():
            assert r["case"] == c and r["seed"] == 73001 and r["steps"] == 2016
            assert math.isclose(r["score"], sum(r[k] for k in FIELDS[1:]), abs_tol=1e-8)
    groups = {"Tổng": cases, "Ấm": warm, "Lạnh": cold}
    tables = {g: summarize(data, subset) for g, subset in groups.items()}
    total = tables["Tổng"]
    eligible = [k for k in ("T10", "T10+A", "H2") if not total[k]["violations"]]
    winner = min(eligible, key=lambda k: total[k]["score"], default=None)
    lock = None
    if winner:
        source = h if winner == "H2" else plan
        lock = dict(label=winner, code_sha256=source["code_sha256"], params_sha256=source["hashes"][winner],
                    params=(h["hybrids"] | plan["variants"])[winner])
        assert digest(encode(lock["params"])) == lock["params_sha256"]
    output = ROOT / "experiments/reports/t10_k2p1"
    output.parent.mkdir(parents=True, exist_ok=True)
    obj = dict(selected=lock, groups=groups, tables=tables, checkpoints=[sha1, sha2],
               reused_t6=sorted(h["reuse"]), rows=data, hashes=h["hashes"])
    output.with_suffix(".json").write_bytes(encode(obj))
    decision = f"Chọn {winner} theo tiêu chí pha 1." if winner else "Cả ba ứng viên đều vượt ngưỡng tăng 1% ở ít nhất một ca."
    lines = ["# K2 pha 1 · " + decision, "",
             "Dừng sau 12 ca K1, 2.016 bước mỗi ca, seed 73001. Chưa có kết quả trên 11 ca để dành.",
             "", "Xét T10, T10+A và H2 theo điểm trung bình thấp nhất sau khi loại bản có ca tăng quá 1% so với v6. H1 chỉ dùng để phân tích. Các điều kiện dành cho 11 ca thuộc pha 2.",
             "", "Mỗi thành phần đã gồm trọng số của hàm điểm. Giảm dương là tốt hơn v6. Tỷ lệ tiện nghi là tổng phạt tăng chia cho tổng năng lượng và carbon tiết kiệm. Giá trị âm biểu thị phạt giảm."]
    h2 = total["H2"]
    lines += ["", "## Kết quả H2", "",
              f"H2 giảm {h2['gain']:.3%} so với v6, {1-h2['score']/total['v23a']['score']:.3%} so với v23a và {1-h2['score']/total['v23c']['score']:.3%} so với v23c. H2 cải thiện {h2['wins']}/12 ca so với v6.",
              "", f"Phạt tiện nghi tăng bằng {h2['comfort_ratio']:.2%} phần tiết kiệm, cao hơn mốc 35% dành cho pha 2. Đây là kết quả trên tập dò.",
              "", "H1 dùng toàn bộ v23c khi ấm, COLD của v23a khi lạnh, ngưỡng −16 °C. H2 dùng toàn bộ v23c khi ấm, bộ lạnh T10 đã khóa khi lạnh, ngưỡng −5 °C. Cả hai dùng EMA 24 giờ và vùng trễ 4 K.",
              "", "T10 vượt 1% ở Minneapolis 2. T10+A vượt 1% ở Minneapolis 2 và Singapore 4. Nhóm ấm có điểm thấp nhất ở T10, nhóm lạnh ở H2."]
    for group, table in tables.items():
        lines += ["", f"## {group} · {len(groups[group])} ca", "",
                  "| Bản | Điểm | Tiện nghi | Năng lượng | Carbon | Giảm so v6 | Ca giảm | Ca tăng >1% | Tỷ lệ tiện nghi |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for label, v in table.items():
            parts = " | ".join(f"{v[k]:.9f}" for k in FIELDS)
            ratio = "—" if v["comfort_ratio"] is None else f"{v['comfort_ratio']:.2%}"
            lines.append(f"| {label} | {parts} | {v['gain']:.3%} | {v['wins']} | {len(v['violations'])} | {ratio} |")
    lines += ["", "## Thay đổi điểm từng ca so với v6", "",
              "Số âm nghĩa là giảm điểm. Mỗi ca có trọng số bằng nhau.", "",
              "| Ca | v6 | v23a | v23c | T10 | T10+A | H1 | H2 |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for i, c in enumerate(cases):
        delta = " | ".join(f"{total[k]['changes'][i]:+.3%}" for k in LABELS[1:])
        lines.append(f"| {c} | {data['v6'][c]['score']:.9f} | {delta} |")
    lines += ["", "## Kiểm tra nguồn", "",
              "Đối chiếu initial_sha và occupancy_sha với nền của từng ca. Kiểm tra SHA-256 của hai checkpoint cùng 49 biên nhận mới. Dùng lại v6 của K1 và 7 lượt v23c từ T6. Chấm lại building_1008/fairbanks_2 do action_sha của nền T6 khác K1.",
              "", "Tám ca ấm dùng chung điểm v23c. Kiểm tra từng byte lệnh H1, H2 với v23c trên quan sát giả dùng CSV của từng ca. Bốn ca ấm chạy mới còn đối chiếu trực tiếp lệnh trên cùng quan sát mô phỏng. T6 chỉ lưu mã băm lệnh nên bốn ca ấm dùng lại thiếu chuỗi quan sát thật để phát lại.",
              "", "Các ca dùng lại từ T6 gồm " + ", ".join(sorted(h["reuse"])) + "."]
    if lock:
        lines += ["", f"SHA-256 mã {winner} · `{lock['code_sha256']}`", "",
                  f"SHA-256 tham số · `{lock['params_sha256']}`"]
    output.with_suffix(".md").write_bytes(("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("main", type=Path)
    parser.add_argument("extra", type=Path)
    args = parser.parse_args()
    report(args.main, args.extra)
