"""Ghép đúng đề xuất áp suất v9 vào phép cân bằng nhiệt của v6 Rule."""

from hashlib import sha256
import json

from research.energy.run_coil_hot_water_pilot import ROOT
from research.submission.validate_notebook import install_inference_server_stub


def source(cell):
    return "".join(cell["source"])


def verified_book(artifact, field):
    payload = (ROOT / artifact["path"]).read_bytes()
    if sha256(payload).hexdigest() != artifact[field]:
        raise ValueError(f"Notebook lệch SHA-256 đã khóa: {artifact['path']}")
    return json.loads(payload)


def unique_replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Không định vị được đúng đoạn điều phối đã khóa.")
    return text.replace(old, new, 1)


def candidate_book(protocol):
    book = verified_book(protocol["baseline"], "local_sha256")
    donor = verified_book(protocol["donor"], "sha256")
    dispatch = next(cell for cell in book["cells"] if "class HeatBalanceDispatchPolicy:" in source(cell))
    origin = next(cell for cell in donor["cells"] if "class HbdDispatch:" in source(cell))
    v6 = source(dispatch)
    v9 = source(origin)
    prefix = "        mixed = r * back + (1.0 - r) * outside"
    last = "        best = int(np.argmin(cost))"
    calculation = v6[v6.index(prefix):v6.index(last)]
    new_call = (
        "        inputs = (temp, low, high, pull, need_low, need_high, gain, tie, outside, water, max_flow, back)\n"
        "        cost, flow, capacity, supply, coil, miss = self._operating_points(p, s, r, *inputs)\n"
    )
    v6 = unique_replace(v6, calculation, new_call)
    cut = '        return {"run": 1, "pressure": float(p[best])'
    midpoint = v9[v9.index("        # Lượt tìm áp suất cao"):v9.index(cut)]
    v6 = unique_replace(v6, cut, midpoint + cut)
    v6 = unique_replace(v6, "np.clip(conductance[best] / np.maximum(full[best], 1e-9)",
                        "np.clip(flow[best] / np.maximum(capacity[best], 1e-9)")
    v6 = unique_replace(v6, '"conductance": conductance[best]', '"conductance": flow[best]')
    marker = "    # --------------------------------------------------------------- action\n"
    operating_points = (
        "    def _operating_points(self, p, s, r, temp, low, high, pull, need_low, need_high,\n"
        "                          gain, tie, outside, water, max_flow, back):\n"
        + calculation + "        return cost, conductance, full, supply, coil, miss\n\n"
    )
    dispatch["source"] = unique_replace(v6, marker, operating_points + marker).splitlines(keepends=True)
    wrapper = next(cell for cell in book["cells"] if "preflush_wrapper" in cell["metadata"].get("tags", ()))
    wrapper["source"] = unique_replace(source(wrapper), "    pass\n",
                                        "    USE_FAN_PRESSURE_MIDPOINT = True\n").splitlines(keepends=True)
    intro = book["cells"][0]
    intro["source"] = (
        "# Smart Buildings 2026 · v6 Rule + áp suất quạt trung gian\n\n"
        "Nền là v6 Rule Version 2 (bài nộp 59612289). Đề xuất áp suất lấy từ v9 Version 1 "
        "(bài nộp 59625098), cùng nhiệt độ gió cấp và tỷ lệ hồi gió với điểm thắng ban đầu. "
        "Giữ quy tắc preflush và chốt Phoenix của v6 Rule.\n\n"
        "Nguồn đối chứng: https://www.kaggle.com/code/tantranmanh/smart-buildings-v6-rule?scriptVersionId=380435058\n\n"
        "Nguồn thay đổi: https://www.kaggle.com/code/tantranmanh/smart-buildings-v9-fan-pressure?scriptVersionId=380540428\n\n"
        + source(intro)
    ).splitlines(keepends=True)
    return book


def policy_type(book):
    install_inference_server_stub()
    namespace = {}
    code = [cell for cell in book["cells"] if cell["cell_type"] == "code"]
    for cell in code[1:-1]:
        exec(compile(source(cell), "<ô policy>", "exec"), namespace)
    return namespace["SubmissionPolicy"]
