"""Đối chiếu độc lập 33 biên nhận và năm điều kiện K2."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean

from tools.report_t10_phase1 import ROOT, FIELDS, read_run, encode, digest


def report(folder):
    plan, data, checksum = read_run(folder, "k2p2", 33)
    result = json.loads((folder / "t10_k2p2_result.json").read_bytes())
    lock = json.loads((ROOT / "experiments/reports/t10_k2p1.json").read_bytes())["selected"]
    assert plan["code_sha256"] == lock["code_sha256"]
    assert digest(encode(plan["hybrids"]["H2"])) == lock["params_sha256"]
    groups = plan["groups"]
    cases = groups["warm"] + groups["cold"]
    labels = ("v6", "v23a", "H2")
    assert set(data) == set(labels) and len(set(cases)) == 11
    for label in labels:
        assert set(data[label]) == set(cases)
        for c, row in data[label].items():
            assert row["seed"] == 73001 and row["steps"] == 2016
            assert all(row[k] == data["v6"][c][k] for k in ("initial_sha", "occupancy_sha"))
            assert math.isclose(row["score"], sum(row[k] for k in FIELDS[1:]), abs_tol=1e-8)
    tables = {}
    for group, subset in {"all": cases, **groups}.items():
        tables[group] = {label: {k: mean(data[label][c][k] for c in subset) for k in FIELDS}
                         for label in labels}
    total = tables["all"]
    for k in labels:
        assert total[k]["score"] == result["results"][k]["score"]

    def reduction(label):
        return 1 - total["H2"]["score"] / total[label]["score"]

    changes = {c: data["H2"][c]["score"] / data["v6"][c]["score"] - 1 for c in cases}
    wins = sum(d < 0 for d in changes.values())
    worst = max(changes, key=changes.get)
    saved = math.fsum(data["v6"][c][k] - data["H2"][c][k] for c in cases for k in ("energy", "carbon"))
    penalty = math.fsum(data["H2"][c]["comfort"] - data["v6"][c]["comfort"] for c in cases)
    ratio = penalty / saved if saved > 0 else None
    tests = dict(v6=reduction("v6") >= .005, v23a=reduction("v23a") >= .002,
                 per_case=changes[worst] <= .01, wins=wins >= 8, comfort=saved > 0 and penalty <= .35 * saved)
    assert tests == result["criteria"]
    verdict = "Đạt" if all(tests.values()) else "Không đạt"
    summary = dict(verdict=verdict, criteria=tests, averages=tables, changes=changes, wins=wins,
                   worst=worst, savings=saved, comfort_delta=penalty, ratio=ratio, groups=groups,
                   reductions={k: reduction(k) for k in ("v6", "v23a")}, locked=lock, rows=data,
                   checkpoint_sha256=checksum, input_sha256=result["input_sha256"])
    output = ROOT / "experiments/reports/t10_k2p2"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.with_suffix(".json").write_bytes(encode(summary))
    lines = [f"# K2 pha 2 · H2 {verdict.lower()} ({sum(tests.values())}/5 điều kiện)", "",
             "11 ca để dành, seed 73001, mỗi ca 2.016 bước. Trọng số mỗi ca bằng nhau. Điểm thấp hơn tốt hơn.",
             "", "| Tiêu chí | Kết quả | Đánh giá |", "|---|---:|---|"]
    metrics = [("Giảm ≥ 0,5% so với v6", f"{reduction('v6'):.4%}"),
               ("Giảm ≥ 0,2% so với v23a", f"{reduction('v23a'):.4%}"),
               ("Tăng tối đa 1% mỗi ca so với v6", f"{changes[worst]:+.4%} ({worst})"),
               ("Giảm ít nhất 8/11 ca so với v6", f"{wins}/11"),
               ("Phạt tiện nghi tăng ≤ 35% phần tiết kiệm", f"{ratio:.4%}" if ratio is not None else "Không tiết kiệm")]
    for (name, value), passed in zip(metrics, tests.values(), strict=True):
        lines.append(f"| {name} | {value} | {'Đạt' if passed else 'Không đạt'} |")
    lines += ["", f"Tổng giảm năng lượng và carbon {saved:.10f}. Tổng thay đổi phạt tiện nghi {penalty:+.10f}.",
              "", "## Điểm trung bình và các thành phần đã nhân trọng số", "",
              "| Nhóm | Bản | Điểm | Tiện nghi | Năng lượng | Carbon |", "|---|---|---:|---:|---:|---:|"]
    for name, table in tables.items():
        group = {"all": "Tổng", "warm": "Ấm", "cold": "Lạnh"}[name]
        for label, values in table.items():
            lines.append(f"| {group} | {label} | " + " | ".join(f"{values[k]:.9f}" for k in FIELDS) + " |")
    lines += ["", "## Điểm từng ca", "", "Cột cuối ghi mức thay đổi H2 so với v6. Số âm là cải thiện.", "",
              "| Ca | v6 | v23a | H2 | Thay đổi |", "|---|---:|---:|---:|---:|"]
    for c in cases:
        values = " | ".join(f"{data[k][c]['score']:.9f}" for k in labels)
        lines.append(f"| {c} | {values} | {changes[c]:+.4%} |")
    lines += ["", "## Phạm vi kiểm chứng", "",
              "Đã kiểm tra SHA-256, trạng thái đầu, chuỗi số người và tổng điểm thành phần trên 33 lượt.",
              "T6 từng dùng building_1017 và building_1011 để chọn g01-02, tức bộ ấm H2. Hai ca này có liên hệ với quá trình chọn tham số.",
              "Trong ba ca nhóm lạnh, chỉ minneapolis_3 dùng dải thời tiết mới. Theo CSV, ca này có 0% bước dùng bộ lạnh.",
              "", f"SHA-256 mã H2 · `{lock['code_sha256']}`", "",
              f"SHA-256 tham số · `{lock['params_sha256']}`", "", f"SHA-256 checkpoint · `{checksum}`"]
    output.with_suffix(".md").write_bytes(("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    report(parser.parse_args().folder)
