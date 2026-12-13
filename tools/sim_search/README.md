# Dò tham số bằng simulator công khai (v21–v24)

Mỗi phiên bản là notebook trước cộng thêm một lớp nhỏ (nằm trong `kaggle_submission/`):

| Bản | Thay đổi | So với v22, simulator (seed 72001, 1440 bước/ca) |
|---|---|---|
| v21 | v12 + lưới áp suất quạt 17 mức + trọng số điện/gas theo giờ đúng reward | −0.065% so với v12 |
| v22 | v21 + BASE_MARGIN 0.02, MARGIN_SIGMA 1.2 | −0.42% so với v21, tốt hơn 8/8 ca |
| v23 | v22 + LEAD_HOURS_PER_K 0.065 | −1.11% trên 14 ca, không ca nào xấu đi |
| v23b | v22 + LEAD_HOURS_PER_K 0.045 | −1.57% trên 14 ca, không ca nào xấu đi |
| v24 | v22 + LEAD_HOURS_PER_K 0.03 | −1.78% trên 14 ca, Fairbanks 2 +0.64% |

14 ca = 8 ca dò + 6 ca giữ lại (danh sách trong `search.py`).

Chạy: cài `gin-config gymnasium absl-py opencv-python-headless pytz seaborn numba scikit-learn plotly matplotlib nbformat`,
đặt dữ liệu cuộc thi (thư mục chứa `smart_buildings/`) rồi sửa đường dẫn trong `search.py`/`runner.py`
(hiện là `/mnt/project-files` và `/home/claude/work`).
- `batch.py cfg.json [hold]`: chạy nhiều bộ tham số (ghi đè lên lớp v22), ghi `batch_log.jsonl`.
- `an.py`: in % thay đổi từng ca so với v22.
- `mk23.py <giá trị> <out.ipynb>`: đóng gói notebook với LEAD_HOURS_PER_K mới.
- `fixpath.py`: thay cell tìm DATA_ROOT bằng bản tự dò trong `/kaggle/input`.
