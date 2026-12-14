"""Dựng riêng notebook v23c từ lớp đã khóa, không ghi lên bản nộp."""
import json

from hvac.registry import ROOT
from hvac.policies.v23c_t6_g01_02.policy import V23CPolicy

OUT = ROOT / "experiments/hvac/notebooks"
T6_G01_02 = {name: value for name, value in vars(V23CPolicy).items() if name.isupper()}


def cell(kind, text):
    row = {"cell_type": kind, "metadata": {}, "source": text.splitlines(keepends=True)}
    return row | ({"execution_count": None, "outputs": []} if kind == "code" else {})


def build_c():
    constants = "".join(f"    {key} = {value!r}\n" for key, value in T6_G01_02.items())
    return write("v23c_t6_g01_02", """# Smart Buildings 2026 · v23c_t6_g01_02

Thay 8 hằng số của `v6_rule` (0.00941) bằng ứng viên `g01-02` từ lượt CMA-ES T6.
Điểm train có trọng số giảm 0,75% so với nền, tốt hơn ở 20/20 lượt. Ứng viên chưa đạt cổng tiện nghi của T6.
Giữ nguyên làm mát sớm bằng gió ngoài và chốt áp suất Phoenix.

Nguồn: mã HBD gốc của nmindui (Apache 2.0).
""", "SubmissionV6 = SubmissionPolicy\n\n\nclass SubmissionPolicy(SubmissionV6):\n" + constants)


def write(name, intro, code):
    book = json.loads((ROOT / "kaggle_submission/v6_rule.ipynb").read_text(encoding="utf-8"))
    book["cells"][0] = cell("markdown", intro)
    # Chèn ngay trước ô chạy máy chủ suy luận.
    server = max(i for i, row in enumerate(book["cells"]) if row["cell_type"] == "code")
    book["cells"].insert(server, cell("code", code))
    for i, row in enumerate(book["cells"]):
        if "id" in row:
            row["id"] = f"{name[:4]}-{i}"
        elif book.get("nbformat_minor", 0) >= 5:
            row["id"] = f"{name[:4]}-{i}"
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.ipynb"
    path.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return path


if __name__ == "__main__":
    print("Đã dựng", build_c())
