# NeurIPS 2026 Smart Buildings — Điều khiển HVAC

> **Không công khai kho mã trước khi làm rõ quyền phân phối.** Giấy phép notebook của une-vie-à-viber **CHƯA XÁC MINH**. Giấy phép Apache 2.0 của mã HBD gốc từ nmindui không xác lập quyền đối với phần này.

Dự án xây bộ điều khiển HVAC để giữ tiện nghi trong khi giảm chi phí năng lượng và phát thải. Điểm mỗi bước kết hợp tiện nghi 60%, chi phí năng lượng 20% và carbon 20%. Điểm càng thấp càng tốt. Các điểm local, sàng lọc, dev và Kaggle được ghi kèm tập chấm để so sánh đúng điều kiện.

[Kết quả T1–T15](reports/tracks/README.md) · [Luồng thử nghiệm](docs/FLOW.md) · [Sổ phiên bản](docs/VERSIONS.md) · [Notebook](kaggle_submission/README.md) · [A–H](reports/v23c/README.md) · [Lịch sử các pha](docs/PHASE_HISTORY.md)

## Thử nghiệm học tăng cường với Residual PPO

Nhóm dùng Proximal Policy Optimization (PPO) để tinh chỉnh các lệnh liên tục của Hybrid P5. **Nhóm dừng thử nghiệm ở D3** vì seed tốt nhất chỉ giảm 0,662% so với mục tiêu 5%, còn seed 47 làm điểm tăng 1,081%. Không seed nào chuyển sang D4.

Sau quyết định này, nhóm nộp riêng cả ba seed lên Kaggle. **Seed 23 đạt 0.05848**, thấp hơn Hybrid P5 (0.05893) khoảng 0,764%. Seed 11 đạt 0.05874 và seed 47 đạt 0.05918. Các điểm public chỉ dùng để đối chiếu vì Kaggle có thể thay đổi tập ca ẩn giữa các lần nộp.

[So sánh ba seed với P5 và lý do dừng](research/rl/README.md) · [Mã PPO](research/rl/ppo_numpy.py) · [Điểm D3](reports/research_iteration_2/r7_4/d3_scores.csv) · [Điểm Kaggle](reports/research_iteration_2/r7_4/ppo_public.csv) · [Tính lại điểm D3](research/rl/report_d3.py)

<!-- hvac-versions:start -->
## Kết quả chính

> [!NOTE]
> **Bản chính là v23c + T11 1,5 K.** Với bài 59840485, **0.00934** là điểm tốt nhất trong các bản dùng hằng số do nhóm dò.

### Kaggle · Điểm công khai

Điểm càng thấp càng tốt. Cột Δ dùng điểm hiển thị của v6 làm mốc. Các bài có thể được chấm trên những tập con khác nhau.

| Phiên bản | Điểm public ↓ | Δ so với v6 | Bản nền | Mã bài |
|:---|---:|---:|:---|---:|
| **[v23c + T11 1,5 K](kaggle_submission/t11_v23c_1p5k.ipynb)** | **0.00934** | −0.744% | v23c | 59840485 |
| **[v23c + A](kaggle_submission/v23c/A.ipynb)** | **0.00934** | −0.744% | v23c | 59854779 |
| v23d H2 | 0.00935 | −0.638% | v6 | 59853340 |
| [v23c + D1](kaggle_submission/v23c/D1.ipynb) | 0.00935 | −0.638% | v23c | 59847507 |
| [v23c · g01-02](kaggle_submission/v23c_t6_g01_02.ipynb) | 0.00936 | −0.531% | v6 | — |
| [v23c + T13-N2](kaggle_submission/v23c_t13_n2.ipynb) | 0.00937 | −0.425% | v23c | 59833911 |
| [v12](kaggle_submission/v12_per_ahu_preheat.ipynb) | 0.00940 | −0.106% | v6 | — |
| [v6](kaggle_submission/v6_rule.ipynb) | 0.00941 | Mốc | v3 | 59612289 |

Tên phiên bản dẫn đến notebook. [Biên nhận Kaggle](docs/experiments/kaggle-results.md) ghi nguồn xác nhận điểm. Bảng chỉ gồm các bản dùng hằng số do nhóm hiệu chỉnh.

<details>
<summary><strong>Chưa có điểm công khai (2)</strong></summary>

| Phiên bản | Nhánh | Mã bài | Trạng thái |
|:---|:---|---:|:---|
| v23d + T11 1,5 K | T10 + T11 | — | Chưa xác nhận mã bài |
| [Early15](kaggle_submission/t14_1_v23c_early15.ipynb) | T14.1 | 59849789 | Chờ điểm |

</details>

### K2 · Kiểm thử nội bộ

**v23d + T11 đạt 5/5 tiêu chí** trên 11 ca, mỗi ca 7 ngày. So với H2, bản này thắng 8 ca, hòa 2 và thua 1.

| Phiên bản | Điểm K2 ↓ | Δ so với v6 | Δ so với H2 |
|:---|---:|---:|---:|
| v23d + T11 1,5 K | 0.01021239 | −1.184% | −0.203% |
| v23d H2 | 0.01023318 | −0.983% | Mốc |
| v6 | 0.01033479 | Mốc | +0.993% |

Trong phép thử riêng trên 8 ca kéo dài 10 ngày, mức thay đổi khi thêm T11 vào v6 là **−0.096%**.

<details>
<summary>Nguồn điểm và cách đối chiếu</summary>

- Điểm v23c + T11 được xác nhận bằng ảnh Kaggle do chủ dự án cung cấp.
- H2 dùng ngưỡng −5 °C và độ trễ 4 K. Hai notebook cho cùng lệnh điều khiển. Tệp nộp cho bài 59853340 chưa xác định.
- Dấu — nghĩa là chưa xác nhận được mã bài. K2 và Kaggle dùng hai tập chấm riêng.

</details>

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
