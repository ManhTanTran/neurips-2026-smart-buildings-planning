"""Gate ghép cặp dùng cho sàng lọc và đánh giá R3–R5."""

from __future__ import annotations

import math

from summarize_iteration2_baselines import metrics, paired


def compare(candidate, reference, protocol, *, group):
    """So điểm đủ cặp và trả kết quả gate đã khóa cho D2/D3/D4."""
    if group not in {"D2", "D3", "D4"}:
        raise ValueError("Gate phát triển chỉ nhận D2, D3 hoặc D4.")
    if not reference or set(candidate) != set(reference):
        raise ValueError("Thiếu cặp đủ horizon để xác minh gate.")
    if not all(math.isfinite(value) and value >= 0 for scores in (candidate, reference) for value in scores.values()):
        raise ValueError("Điểm lệch miền hợp lệ.")
    a, b = metrics(candidate), metrics(reference)
    if group == "D4":
        mean_pass = a["mean"] < b["mean"]
    else:
        mean_pass = a["mean"] <= b["mean"] * (1 - protocol["primary_min_relative_improvement"]) and b["mean"] > 0
    gates = {
        "mean": mean_pass,
        "p90": a["p90"] <= b["p90"] * (1 + protocol["p90_max_relative_regression"]),
        "worst": a["worst"] <= b["worst"] * (1 + protocol["worst_max_relative_regression"]),
    }
    return {
        "group": group, "candidate": a, "reference": b, "gates": gates,
        "paired": paired(candidate, reference), "pass": all(gates.values()),
    }


def choose_finalists(incumbent, candidate_scores, reference_ids, protocol, reference_scores=None, task_gates=None):
    """Chọn tối đa hai ứng viên dựa trên điểm D2, giữ cả đối chứng ablation."""
    if set(candidate_scores) != set(reference_ids):
        raise ValueError("Danh sách ứng viên và đối chứng phải khớp.")
    sources = {**(reference_scores or {}), **candidate_scores, "incumbent": incumbent}
    comparisons = {}
    for policy, scores in candidate_scores.items():
        compared_to = reference_ids[policy]
        if compared_to == policy or compared_to not in sources:
            raise ValueError(f"Đối chứng ablation không hợp lệ cho {policy}.")
        reference = sources[compared_to]
        primary = compare(scores, incumbent, protocol, group="D2")
        ablation = primary if compared_to == "incumbent" else compare(scores, reference, protocol, group="D2")
        comparisons[policy] = {"incumbent": primary, "ablation": ablation, "ablation_reference": compared_to}
        if task_gates and policy in task_gates:
            comparisons[policy]["task_gates"] = task_gates[policy]
    eligible = [
        name for name, value in comparisons.items()
        if value["incumbent"]["pass"] and value["ablation"]["pass"]
        and all(gate["pass"] for gate in value.get("task_gates", {}).values())
    ]
    eligible.sort(key=lambda name: (comparisons[name]["incumbent"]["candidate"]["mean"], name))
    finalists, deep_policies = [], []
    for name in eligible:
        reference = reference_ids[name]
        required = [p for p in (name, reference) if p != "incumbent" and p not in deep_policies]
        if len(deep_policies) + len(required) <= 2:
            deep_policies.extend(required)
            finalists.append(name)
    return {"finalists": finalists, "deep_policies": deep_policies, "comparisons": comparisons}


def pick_incumbent(incumbent_id, finalists, evaluation_d3, evaluation_d4):
    """Giữ ứng viên đầu bảng D3 trong số đã qua cả D3 và D4."""
    finalist_set = set(finalists)
    if len(finalists) > 2 or len(finalist_set) != len(finalists):
        raise ValueError("Mỗi phase chỉ có tối đa hai suất chạy sâu.")
    if set(evaluation_d3) != finalist_set or set(evaluation_d4) != finalist_set:
        raise ValueError("Phải có đúng đánh giá D3 và D4 của các finalist đã chọn.")
    if any(evaluation_d3[name]["group"] != "D3" or evaluation_d4[name]["group"] != "D4" for name in finalists):
        raise ValueError("Không dùng sai nhóm để thay gate D3 hoặc D4.")
    passed = [name for name in finalists if evaluation_d3[name]["pass"] and evaluation_d4[name]["pass"]]
    return min(passed, key=lambda name: (evaluation_d3[name]["candidate"]["mean"], name)) if passed else incumbent_id
