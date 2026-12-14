# Dò tham số bằng simulator công khai (S21–S24)

Mỗi phiên bản là notebook trước cộng thêm một lớp nhỏ (nằm trong `kaggle_submission/`):

| Bản | Thay đổi | So với S22, simulator (seed 72001, 1440 bước/ca) |
|---|---|---|
| S21 | v12 + lưới áp suất quạt 17 mức + trọng số điện/gas theo giờ đúng reward | −0.065% so với v12 |
| S22 | S21 + BASE_MARGIN 0.02, MARGIN_SIGMA 1.2 | −0.42% so với S21, tốt hơn 8/8 ca |
| S23 | S22 + LEAD_HOURS_PER_K 0.065 | −1.11% trên 14 ca, không ca nào xấu đi |
| S23b | S22 + LEAD_HOURS_PER_K 0.045 | −1.57% trên 14 ca, không ca nào xấu đi |
| S24 | S22 + LEAD_HOURS_PER_K 0.03 | −1.78% trên 14 ca, Fairbanks 2 +0.64% |

14 ca = 8 ca dò + 6 ca giữ lại (danh sách trong `search.py`).

Các tên S21–S24 phân biệt dòng dò mô phỏng với T8, T9 và T10. Giữ tên notebook nguồn ở [danh mục](../../kaggle_submission/README.md). Tên S23b chỉ biến thể của S22 dùng LEAD_HOURS_PER_K bằng 0.045.

Bộ dò cần starter-kit của cuộc thi và môi trường mô phỏng đầy đủ. Dữ liệu được đọc từ starter-kit ở gốc kho. Nhật ký và bản dựng mới nằm dưới experiments/sim_search.

- batch.py chạy nhiều bộ tham số với tệp cấu hình JSON.
- an.py in phần trăm thay đổi từng ca so với S22.
- mk23.py đóng gói biến thể với LEAD_HOURS_PER_K mới.
- fixpath.py tạo bản sao có ô tự dò DATA_ROOT trên Kaggle.
