# NeurIPS 2026 Smart Buildings — Điều khiển HVAC

> **Không công khai kho mã trước khi làm rõ quyền phân phối.** Giấy phép notebook của une-vie-à-viber **CHƯA XÁC MINH**. Giấy phép Apache 2.0 của mã HBD gốc từ nmindui không xác lập quyền đối với phần này.

Dự án xây bộ điều khiển HVAC để giữ tiện nghi trong khi giảm chi phí năng lượng và phát thải. Điểm mỗi bước kết hợp tiện nghi 60%, chi phí năng lượng 20% và carbon 20%. Điểm càng thấp càng tốt. Các điểm local, sàng lọc, dev và Kaggle được ghi kèm tập chấm để so sánh đúng điều kiện.

[Kết quả T1–T15](reports/tracks/README.md) · [Luồng thử nghiệm](docs/FLOW.md) · [Sổ phiên bản](docs/VERSIONS.md) · [Notebook](kaggle_submission/README.md) · [A–H](reports/v23c/README.md) · [Lịch sử các pha](docs/PHASE_HISTORY.md)

<!-- hvac-versions:start -->
## Kết quả chính

**Bản chính là v23c + T11 1,5 K.** Với bài 59840485, **0.00934** là điểm tốt nhất trong các bản dùng hằng số do nhóm dò. Các bài thử với hằng số bên ngoài không nằm trong sổ này.

| Bản | Nền | Track | Mã bài | Trạng thái | Public | K2 để dành |
|---|---|---|---:|---|---:|---:|
| v6 | v3 | HVAC | 59612289 | COMPLETE | 0.00941 | 0.01033479 |
| v12 | v6 | T2 | — | COMPLETE | 0.00940 | — |
| v23c · 8 hằng số g01-02 | v6 | T6 | — | COMPLETE | 0.00936 | — |
| v23c + T13-N2 | v23c | T13 | 59833911 | COMPLETE | 0.00937 | — |
| v23c + T11 1,5 K | v23c | T11 | 59840485 | COMPLETE | 0.00934 | — |
| v23d H2 · ngưỡng −5 °C, trễ 4 K | v6 | T10 | 59853340 | PENDING | — | 0.01023318 |
| v23d + T11 1,5 K | v23d | T10 + T11 | — | PENDING | — | 0.01021239 |
| A | v23c | dev14 | 59854779 | PENDING | — | — |
| D1 | v23c | dev14 | 59847507 | PENDING | — | — |
| Early15 | v23c | T14.1 | 59849789 | PENDING | — | — |

**K2** · 11 ca để dành, 7 ngày mỗi ca. v23d + T11 đạt 5/5 tiêu chí, −1.184% so với v6 và −0.203% so với H2 (8 thắng, 2 hòa, 1 thua). Ở phép thử riêng 10 ngày trên 8 ca với v6, T11 chỉ giảm 0.096%.

Điểm v23c + T11 do chủ dự án xác nhận bằng ảnh Kaggle. **Bài H2 59853340** · Tệp nộp chưa xác định. Cả hai cách đóng gói đều khớp lệnh. PENDING chỉ áp dụng cho điểm công khai. Dấu — ở cột mã bài nghĩa là chưa có ID được xác nhận.

[Các tập chấm và SHA-256](docs/VERSIONS.md) · [Các hướng đã dừng](docs/experiments/README.md)
<!-- hvac-versions:end -->

## Cấu trúc và cài đặt

- [Policy](hvac/policies/) chứa mã chạy được. [Sổ phiên bản](hvac/versions.json) lưu nền, tập chấm, điểm và thông tin từng bài nộp.
- [Nghiên cứu](research/) và [báo cáo T1–T15](reports/tracks/README.md) ghi lại các thử nghiệm. [ML HBD](research/ml_hbd/) dùng tiến trình riêng.
- [Công cụ](tools/) dựng và kiểm tra [notebook](kaggle_submission/README.md). ZIP mô phỏng và NPZ lớn ở ngoài Git.

Dùng Python 3.12 trong môi trường dự án. Các lệnh dưới đây chỉ cần nhóm thư viện kiểm tra ngoại tuyến.

~~~powershell
python -m pip install numpy pytest threadpoolctl
python -X utf8 -B -m pytest -q tests/hvac/test_v23_parity.py tests/hvac/test_track_tools.py tests/hvac/test_version_ledger.py
python -X utf8 -B -m tools.update_versions --check
~~~

Tra lớp bằng `from hvac.registry import policy_type`, rồi gọi `policy_type("v23c_t11")` để lấy bản chính hoặc `policy_type("v23d")` để lấy H2. Hai lệnh này chỉ nạp lớp điều khiển.

## Đóng gói và cập nhật kết quả

`python -X utf8 -B -m tools.build_v23c` dựng v23c từ mã Python và notebook v6 đã khóa. Đầu ra nằm trong `experiments/hvac/notebooks/`. Các gói P2 cần thêm starter-kit và dữ liệu Hot Loop.

Sau khi đối chiếu [biên nhận](docs/experiments/kaggle-results.md), sửa sổ JSON rồi chạy `python -X utf8 -B -m tools.update_versions`. Lệnh sinh cả sơ đồ, các bảng và mục lục notebook. [Hướng dẫn kiểm thử](reports/refactor/dot2.md) ghi các nhóm cần dữ liệu ngoài Git và simulator.

## Các hướng đã dừng

T3, T4 và T7 dừng sau phân tích. T9 và T13 chưa chứng minh đủ lợi ích của bộ lập kế hoạch. T14 chưa đủ bằng chứng để triển khai học lịch khởi động toàn tòa. Xem [lý do dừng](docs/experiments/README.md) và [tài liệu lưu trữ](docs/archive/README.md).

## Nguồn tham khảo

Ý tưởng đổi hai bộ tham số theo thời tiết của v23d tham khảo notebook của une-vie-à-viber. **Các hằng số của v23d do nhóm dò.** T10 từng chấm hai bộ `MILD` và `COLD` của tác giả này làm mốc. Nhóm ấm của T10 khởi động từ `MILD`. v23d dùng bộ ấm v23c của T6 và bộ lạnh do T10 dò, không dùng bộ ấm của T10.

Xem [nguồn HBD của nmindui và phạm vi giấy phép](hvac/policies/v0_baseline/SOURCE.md).
