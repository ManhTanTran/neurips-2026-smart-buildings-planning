# Kết quả T1–T15

Mỗi hàng dẫn đến báo cáo ở thời điểm chốt và mã tương ứng. Khi trạng thái nộp thay đổi, xem [sổ phiên bản](../../docs/VERSIONS.md). Kết quả mô phỏng, kiểm tra CPU và điểm công khai có phạm vi khác nhau.

| Track | Nội dung và kết luận | Mã hoặc bằng chứng |
|---|---|---|
| [T1](t1.md) | Xung sưởi theo AHU, giữ bản thử | [Thí nghiệm](../../research/t1/) · [Mốc 6 ca](fast_6.md) |
| [T2](t2.md) | Thời gian khởi động từng AHU | [Thí nghiệm](../../research/t2/) · [v12](../../kaggle_submission/v12_per_ahu_preheat.ipynb) |
| [T3](t3.md) | Sàn nhiệt đêm và cuối tuần, dừng sau phân tích | [Số liệu](t3.json) |
| [T4](t4.md) | Nhận biết phòng trống, dừng sau phân tích | [Số liệu](t4.json) |
| [T5](t5.md) | Tách năm thành phần ML HBD, chỉ v15d có notebook đã chấm | [Thí nghiệm](../../research/t5/) · [Nghiên cứu gốc](../../research/ml_hbd/) |
| [T6](t6.md) | Bộ g01-02 tạo v23c, giữ kết quả 166/180 | [CMA-ES](../../research/energy/tune_v16.py) · [Gói Linux](../../tools/build_t6_kaggle.py) |
| [T7](t7.md) | Nồi hơi và bình nước nóng, dừng sau phân tích | [Số liệu](t7.json) |
| [T8](t8.md) | Xả gió cuối tuần, chọn C | [Thí nghiệm](../../research/t8/) · [Gói CPU](../../notebooks/t8_weekend_flush_kaggle.ipynb) |
| [T9](t9.md) | Lập kế hoạch ban đêm, dừng sau bước 4 | [Thí nghiệm](../../research/t9/) · [Lớp dùng chung với T13](../../hvac/policies/v22_night_planner/policy.py) |
| [T10](t10.md) | H2 dùng bộ lạnh T10 và bộ ấm v23c | [K1](../../research/t10/) · [K2](t10_k2.md) · [Pha 1](t10_k2p1.md) · [Pha 2](t10_k2p2.md) · [H2 + T11](t10_k2p2t11.md) |
| [T11 tính trước](t11.md) | Phép đo trần 1–3 giờ, chưa thấy kết quả chốt | [Thí nghiệm](../../research/t11_lookahead/) |
| [T11 phòng trống](t11_occupancy.md) | So nhiều mức nới và kiểm tra hồi phục | [Mức nới](t11_occupancy_depths.md) · [Seed 74112](t11_occupancy_74112.md) · [10 ngày](t11_recovery.md) · [Mã](../../research/t11_occupancy/) |
| [T12](t12.md) | Chẩn đoán Minneapolis và dự phòng hồi nhiệt | [P0](../../research/t12/P0.md) · [P1](../../research/t12/P1.md) |
| [T13](t13.md) | Trữ lạnh theo phòng, không đạt mục tiêu giảm 2% | [N2](../../research/t13/) · [Biên nhận](t13_submission.json) |
| [T14](t14.md) | Chưa đầu tư học lịch khởi động toàn tòa | [14.1](t14_1.md) · [14.2](t14_2.md) · [Bảng cặp](../t14/README.md) |
| [T15](t15.md) | Chỉ M2 qua ngưỡng xin duyệt tiếp. O dùng nhãn tương lai | [Can thiệp và giới hạn tái lập](../../research/t15/) |

Những báo cáo đã khóa có thể nêu đối chứng dùng hằng số bên ngoài. Các bản đó không có trong registry. [Báo cáo hợp nhất](../refactor/dot2.md) liệt kê nguồn bị loại và giới hạn kiểm thử.
