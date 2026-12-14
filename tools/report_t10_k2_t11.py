"""Tính lại năm tiêu chí và so từng cặp H2/T11 từ biên nhận Kaggle."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean

from tools.report_t10_phase1 import ROOT, FIELDS, read_run, encode


def compare(rows, other, cases):
    return 1 - mean(rows[c]["score"] for c in cases) / mean(other[c]["score"] for c in cases)


def metrics(rows, data, cases):
    base = data["v6"]
    changes = {c: rows[c]["score"] / base[c]["score"] - 1 for c in cases}
    savings = math.fsum(base[c][k] - rows[c][k] for c in cases for k in ("energy", "carbon"))
    penalty = math.fsum(rows[c]["comfort"] - base[c]["comfort"] for c in cases)
    ratio = penalty / savings if savings > 0 else None
    wins = sum(x < 0 for x in changes.values())
    worst = max(changes, key=changes.get)
    v6 = compare(rows, base, cases)
    v23a = compare(rows, data["v23a"], cases)
    tests = dict(v6=v6 >= .005, v23a=v23a >= .002, per_case=changes[worst] <= .01,
                 wins=wins >= 8, comfort=savings > 0 and penalty <= .35 * savings)
    return dict(v6=v6, v23a=v23a, worst=worst, per_case=changes[worst], wins=wins, comfort=ratio,
                saved=savings, penalty=penalty, tests=tests)


def report(folder, previous):
    plan, rows, sha = read_run(folder, "k2p2t11", 22)
    old, data, old_sha = read_run(previous, "k2p2", 33)
    result = json.loads((folder / "t10_k2p2t11_result.json").read_bytes())
    assert plan["reference"] == data and plan["previous_sha256"] == old_sha
    assert plan["locked_code_sha256"] == old["code_sha256"]
    assert plan["hybrids"]["H2"] == old["hybrids"]["H2"]
    assert all(plan["files"][n] == v for n, v in old["files"].items())
    cases = old["groups"]["warm"] + old["groups"]["cold"]
    assert len(set(cases)) == 11
    changed = [c for c in cases if any(rows["H2"][c][k] != data["H2"][c][k] for k in (*FIELDS, "action_sha"))]
    data.update(rows)
    for label, group in data.items():
        assert set(group) == set(cases)
        for case, r in group.items():
            assert r["steps"] == 2016 and r["seed"] == 73001
            assert all(r[k] == data["v6"][case][k] for k in ("initial_sha", "occupancy_sha"))
            assert math.isclose(r["score"], sum(r[k] for k in FIELDS[1:]), abs_tol=1e-8)
    scores = {k: metrics(rows[k], data, cases) for k in ("H2", "T11")}
    assert all(d["tests"] == result[k]["criteria"] for k,d in scores.items())
    tables = {}
    for group, subset in {"all": cases, **old["groups"]}.items():
        tables[group] = {k: {f: mean(data[k][c][f] for c in subset) for f in FIELDS}
                         for k in ("v6", "v23a", "H2", "T11")}
    candidate, base = rows["T11"], rows["H2"]
    delta = {c: candidate[c]["score"]/base[c]["score"] - 1 for c in cases}
    steps = sum(r["relaxed_steps"] for r in candidate.values())
    same = [c for c in cases if candidate[c]["action_sha"] == base[c]["action_sha"]]
    gain = compare(candidate, base, cases)
    passed = sum(scores["T11"]["tests"].values())
    dest = ROOT / "experiments/reports/t10_k2p2t11"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.with_suffix(".json").write_bytes(encode(dict(scores=scores, averages=tables, vs_h2=delta,
        gain_vs_h2=gain, identical_actions=same, changed_h2=changed, checkpoint=sha, previous=old_sha,
        notebook=plan["notebook_sha256"], rows=data, groups=old["groups"])))
    lines = [f"# v23d + T11 1,5 K · đạt {passed}/5 tiêu chí K2",
             "", f"Điểm trung bình của T11 thay đổi {-gain:+.5%} so với H2. Trên 11 ca, T11 tốt hơn ở {sum(x < 0 for x in delta.values())} ca, bằng điểm ở {sum(x == 0 for x in delta.values())} ca và kém hơn ở {sum(x > 0 for x in delta.values())} ca.",
             "", f"T11 nới biên trong {steps} bước trên {sum(r['relaxed_steps'] > 0 for r in candidate.values())} ca. Có {len(same)} ca trùng SHA-256 chuỗi lệnh với H2.",
             "", "| Tiêu chí | H2 | H2 + T11 | T11 đạt |", "|---|---:|---:|---|"]
    for key, name in (("v6","Giảm ≥ 0,5% so với v6"), ("v23a","Giảm ≥ 0,2% so với v23a"),
                      ("per_case","Tăng tối đa 1% mỗi ca so với v6"), ("wins","Giảm ít nhất 8/11 ca so với v6"),
                      ("comfort","Phạt tiện nghi tăng ≤ 35% phần tiết kiệm so với v6")):
        values = []
        for d in scores.values():
            value = d[key]
            values.append(f"{value}/11" if key == "wins" else ("—" if value is None else f"{value:.5%}"))
        lines.append(f"| {name} | {values[0]} | {values[1]} | {'Đạt' if scores['T11']['tests'][key] else 'Không đạt'} |")
    lines += ["", "## Điểm và thành phần có trọng số", "", "| Nhóm | Bản | Điểm | Tiện nghi | Năng lượng | Carbon |",
              "|---|---|---:|---:|---:|---:|"]
    for group, table in tables.items():
        name = {"all":"Tổng", "warm":"Ấm", "cold":"Lạnh"}[group]
        for k, v in table.items():
            lines.append(f"| {name} | {k} | " + " | ".join(f"{v[f]:.10f}" for f in FIELDS) + " |")
    lines += ["", "## Đối chiếu từng ca", "", "T11 là bản v23d + T11 1,5 K. Thay đổi âm biểu thị điểm giảm.",
              "", "| Ca | H2 | T11 | So H2 | So v6 | Bước nới | Lượt phòng nới |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for c in cases:
        r = candidate[c]
        lines.append(f"| {c} | {base[c]['score']:.10f} | {r['score']:.10f} | {delta[c]:+.5%} | "
                     f"{r['score']/data['v6'][c]['score']-1:+.5%} | {r['relaxed_steps']} | {r['relaxed_zone_steps']} |")
    lines += ["", "## Kiểm tra nguồn", "",
              "Mỗi ca chạy 2.016 bước, seed 73001. H2 và T11 chạy cùng phiên Kaggle CPU. Dùng lại v6 và v23a từ K2 pha 2. Đã kiểm SHA-256, trạng thái đầu, chuỗi số người và tổng điểm thành phần.",
              "", f"H2 trùng điểm thành phần và mã băm lệnh của phiên cũ ở {11-len(changed)}/11 ca.",
              "", "T6 từng dùng building_1017 và building_1011 để chọn bộ ấm. Chỉ minneapolis_3 là dải thời tiết mới trong nhóm lạnh.",
              "", f"SHA-256 notebook T11 · {plan['notebook_sha256']}", "", f"SHA-256 checkpoint · {sha}"]
    if changed:
        lines.append("Các ca H2 khác phiên cũ gồm " + ", ".join(changed) + ".")
    dest.with_suffix(".md").write_bytes(("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("previous", type=Path)
    args = parser.parse_args()
    report(args.folder, args.previous)
