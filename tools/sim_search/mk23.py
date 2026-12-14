from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
import nbformat, sys, copy
v=sys.argv[1]
nb=nbformat.read(str(ROOT / "kaggle_submission/v22_submission.ipynb"),4)
i=[k for k,c in enumerate(nb.cells) if 'SmartBuildingsInferenceServer(' in c.source and c.cell_type=='code'][-1]
nb.cells.insert(i,nbformat.v4.new_code_cell(f"""V22Final = SubmissionPolicy
class SubmissionPolicy(V22Final):
    # v24: khởi động sớm ngắn hơn. Dò theo điểm thật trên simulator (8 ca dò + 6 ca giữ lại).
    LEAD_HOURS_PER_K = {v}   # CMA cũ: 0.1311"""))
nb.cells.insert(i,nbformat.v4.new_markdown_cell(f"## v24 = v22 + thời gian khởi động sớm ngắn hơn (LEAD_HOURS_PER_K {v})\n\nCMA cũ chỉnh với ràng buộc tiện nghi 25% nên khởi động sớm quá. Dò lại theo đúng điểm của cuộc thi: giảm hệ số giờ khởi động theo mỗi K thiếu nhiệt từ 0.131 xuống {v}."))
for c in nb.cells: c.pop("id",None)
nbformat.validate(nb)
output = ROOT / "experiments/sim_search" / Path(sys.argv[2]).name
output.parent.mkdir(parents=True, exist_ok=True)
nbformat.write(nb, output)
