"""Đóng gói bản v6 dựa trực tiếp trên notebook CMA, giữ nguyên đường nộp Kaggle."""

import argparse
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SUBMISSION = ROOT / "kaggle_submission"
BASE = SUBMISSION / "energy-hbd-cma.ipynb"
BASE_SHA = "46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b"


def code(source, tag):
    return {"cell_type": "code", "metadata": {"tags": [tag]}, "execution_count": None,
            "outputs": [], "source": source.splitlines(keepends=True)}


def build(arm):
    raw = BASE.read_bytes()
    if sha256(raw).hexdigest() != BASE_SHA:
        raise ValueError("SHA-256 của notebook nền CMA khác bản đã khóa.")
    notebook = json.loads(raw)
    label = "quy tắc" if arm == "rule" else "mô hình giá trị R0"
    header = f"""# Smart Buildings 2026 · v6_{arm}

Bổ sung làm mát sớm bằng gió ngoài vào `energy-hbd-cma.ipynb` bằng {label}.
Giữ nguyên 15 tham số CMA-ES g04-06 và chốt áp suất Phoenix. Mã HBD gốc của nmindui theo Apache 2.0.
Cửa sổ 3,5 giờ và các ngưỡng gió ngoài lấy từ Phase 5 tại commit `b2598ab`.
"""
    notebook["cells"][0]["source"] = header.splitlines(keepends=True)
    local_source = Path(__file__).with_name("preflush.py").read_text(encoding="utf-8")
    shared, _, rule = local_source.partition("\n\nclass RulePreflush:")
    additions = [code(shared, "preflush_shared")]
    if arm == "rule":
        additions.append(code("class RulePreflush:" + rule, "preflush_decision"))
        selector = "RulePreflush"
    else:
        from research.energy.preflush_r0_package import cells

        additions.extend(code(source, tag) for source, tag in cells())
        selector = "R0Preflush"
        notebook["cells"][0]["source"].extend([
            "Đọc mô hình và prior triển khai Phase 5 từ `b2598ab`, nhúng trọng số để chạy ngoại tuyến.\n",
            "Bộ quan sát RLS chỉ cấp đặc trưng cho quyết định, dựa trên lệnh thực và lịch sử cảm biến.\n",
            "Nguồn RLS, hình học, đặc trưng và tham số nằm trong các ô tương ứng.\n",
        ])
    wrapper = f"SubmissionCMA = SubmissionPolicy\n\n\nclass SubmissionPolicy(PreflushControl, {selector}, SubmissionCMA):\n    pass\n"
    notebook["cells"][5:5] = [*additions, code(wrapper, "preflush_wrapper")]
    output = SUBMISSION / f"v6_{arm}.ipynb"
    serialized = (json.dumps(notebook, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    if output.exists() and output.read_bytes() == serialized:
        return output
    with output.open("xb") as stream:
        stream.write(serialized)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("rule", "ml"))
    print(f"Đã đóng gói {build(parser.parse_args().arm).name}.")
