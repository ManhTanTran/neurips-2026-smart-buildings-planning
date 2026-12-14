# Đợt 1 · Đối chiếu policy v23 và T11

Mốc `origin/main` vẫn là `8d7e4fa` sau khi fetch. [Sổ phiên bản](../../docs/VERSIONS.md) tách kết quả nội bộ khỏi điểm công khai. Trạng thái và SHA-256 nằm trong [versions.json](../../hvac/versions.json).

> **Không công khai repo trước khi làm rõ quyền phân phối.** Giấy phép notebook của une-vie-à-viber **CHƯA XÁC MINH**. [Nguồn và giấy phép HBD của nmindui](../../hvac/policies/v0_baseline/SOURCE.md).

## Điều chỉnh sau khi duyệt đợt 1

Ngày 14/12/2026, gỡ **v23a, v23a + T11 và v23b** trên `refactor/hop-nhat` vì ba bản dùng hằng số từ notebook của une-vie-à-viber có giấy phép chưa xác minh.

- Gỡ các thư mục `v23a_regime_full`, `v23a_t11`, `v23b_regime_mass` dưới `hvac/policies/` và ba notebook `v23a_regime_full.ipynb`, `t11_v23a_1p5k.ipynb`, `v23b_regime_mass.ipynb` dưới `kaggle_submission/`.
- Bỏ các mục tương ứng khỏi sổ phiên bản, kiểm thử, bảng băm và nguồn sinh tài liệu. Registry tra trực tiếp sổ nên cả mã và tên thư mục cũ đều không còn đăng ký. Giữ nguyên các commit trước, bản nguồn ở các checkout khác, báo cáo track cũ và kế hoạch kiểm kê.
- Bản chính là **v23c + T11 1,5 K**. **0.00934** là điểm tốt nhất trong các bản dùng hằng số do nhóm dò. Các bài thử với hằng số bên ngoài không nằm trong sổ này. [Sơ đồ](../../docs/FLOW.md) ghi rõ nền v6 của T10, mốc g01-02 của v23c và hai bộ tham số thực sự dùng trong H2.

## Nguồn đã giữ

- Đợt 1 ban đầu lưu 81 tệp chưa commit. Đã băm SHA-256 trước khi chép và kiểm lại cả hai đầu cùng nội dung staged. [Bảng băm hiện tại](dot1_sha256.json) còn 79 tệp sau khi bỏ hai notebook lấy từ W01. Notebook thứ ba đã có trong Git nên không thuộc nhóm 81 tệp.
- W01 còn 22 tệp trong bảng, gồm v23c, v23c + T11 và 20 tệp mã, kiểm thử, notebook T14. W10 có 56 tệp dưới `research/t12/` và notebook P1. Xem [kiểm kê](../../docs/refactor_plan.md#kiem-ke) để tra nguồn. Giữ nguyên cả xuống dòng CRLF. Trong nhóm T12, 13 tệp mã và tài liệu còn đường dẫn tuyệt đối trên Windows. Dời và sửa đường dẫn thuộc đợt 2.
- T10 `db53c1a` cung cấp H2 khóa và H2 + T11. Bản H2 đóng gói khác lấy từ W01. Bản v6 + T11 lấy từ phiên hồi phục ở `05769d6`. Chỉ đọc các ô định nghĩa policy trong bản nộp. Với phiên hồi phục, đọc mô-đun HVAC, hai mốc thời gian và lớp `Treatment` trong gói nhúng, không chạy trình mô phỏng hay trình phục vụ Kaggle.

## Mốc kiểm thử

Python 3.12.13, `-X utf8 -B`, tắt tự nạp plugin và cache pytest. Các lượt trong bảng dùng `tests/` với `--ignore=tests/hvac/test_parity.py`. Tệp này có 8 trường hợp P2 gọi `load_hybrid_environment`. Loại trước thu thập để tránh khởi tạo simulator. Không có bài bị pytest đánh dấu skip.

| Thời điểm | Dữ liệu EDA | Đạt | Không đạt | Lỗi thiết lập |
|---|---|---:|---:|---:|
| Trước khi chép | Worktree mới | 19 | 0 | 11 |
| Trước khi chép | Đọc từ W01 | 29 | 1 | 0 |
| Sau khi lưu T12/T14, trước khi tách policy | Đọc từ W01 | 39 | 1 | 0 |
| Sau khi tách policy | Đọc từ W01 | 56 | 1 | 0 |
| Sau khi đăng ký và kiểm tra sổ | Đọc từ W01 | 57 | 1 | 0 |
| Sau khi đăng ký và kiểm tra sổ | Worktree mới | 47 | 0 | 11 |
| Sau khi gỡ ba bản | Worktree mới | 42 | 0 | 11 |
| Sau khi gỡ ba bản | Đọc từ W01 | 52 | 1 | 0 |

- Worktree mới thiếu `starter-kit/smart_buildings/training_set.yaml`. Sáu bài trong `test_inspect_data.py` và năm bài trong `test_plot_distributions.py` dừng ở fixture.
- Để kiểm tra được cả 11 bài, dùng hook pytest khi thu thập, chỉ trỏ `STARTER_KIT_ROOT` và `STARTER_ROOT` của hai mô-đun trên tới starter kit của W01. Bật `GIT_OPTIONAL_LOCKS=0`. Không sửa tệp kiểm thử EDA, dữ liệu, manifest hoặc điều kiện kiểm tra. `tests/eda/test_inspect_data.py:92` luôn thất bại vì có thêm `building_0500/minneapolis_1` ngoài manifest. 14 cảnh báo từ thư viện đồ họa đã có ở mốc đầu.
- Sau khi chép T14, lượt thu thập đầu tiên thiếu `nbformat`. Đã cài nbformat 5.11.1 cùng phụ thuộc trong `.venv/kiem-thu` riêng ở worktree mới, bổ sung thư mục này vào đường dẫn Python cho các lượt tiếp theo. Không thay đổi môi trường R2 dùng chung.

## Kiểm tra bổ sung sau khi gỡ

- Số bài trong `tests/` giảm 5 do bỏ ba lượt đối chiếu 7 ngày và hai ca kiểm tra T11 trên nền đã gỡ. Không phát sinh lỗi mới.
- `research/` đạt **121/121** bài, gồm 47 bài controller và 74 bài trong các nhóm v23c. Chạy trực tiếp từ thư mục nguồn thiếu `project.py` và đường dẫn dữ liệu của gói. Đã chạy lại heating, margin và seeds với gói tạm sinh bằng `payload()`, kèm tệp P0 và kiểm thử dev14. Hai bộ kiểm thử overlay dùng thư mục tạm chứa bản sao mã, kiểm kê giao diện và hai cấu hình từ W01. Không sửa starter kit hay chạy mô phỏng.
- Cả 16 policy trong registry nạp được. Không phát hiện liên kết hỏng trong tài liệu đã sửa. So với `171f1c7`, còn nguyên 95 lượt tham chiếu nội bộ thiếu đích trong 23 tài liệu khác, chủ yếu là đường dẫn tới báo cáo và cấu hình cũ. Không sửa tài liệu lưu trữ ở lượt này.

## So sánh lệnh

[Kiểm thử](../../tests/hvac/test_v23_parity.py) dùng 2 AHU, 8 phòng, quan sát float32, 7 ngày liên tục, giờ làm việc có phòng trống, mất một hoặc cả hai cảm biến ngoài trời và mất số đo nhiệt độ phòng. So tập khóa, kiểu, kích thước và byte từng mảng liên tục lẫn rời rạc. Kiểm thêm lệnh đầu sau reset. Các bản đổi bộ đều chuyển 3 lần. Không có bước dùng lệnh dự phòng do ngoại lệ.

| Mã import | Notebook đối chiếu | Bước khớp | Reset | SHA-256 lệnh, 12 ký tự đầu |
|---|---|---:|---|---|
| `v6` | v6_rule | 2.016/2.016 | Đạt | `8e0c7842a1cd` |
| `v23c` | v23c_t6_g01_02 | 2.016/2.016 | Đạt | `e183732ac1ca` |
| `v23d` | v23d_h2_locked và v23d_t6_warm_t10_cold | 2.016/2.016 cho cả hai | Đạt | `70fa738e4357` |
| `v6_t11` | t11_recovery_v6-t11 | 2.016/2.016 | Đạt | `8e0c7842a1cd` |
| `v23c_t11` | t11_v23c_1p5k | 2.016/2.016 | Đạt | `e183732ac1ca` |
| `v23d_t11` | t11_v23d_1p5k | 2.016/2.016 | Đạt | `70fa738e4357` |

Hai notebook H2 được so trực tiếp trong cùng lượt với policy. H2 chờ tất cả cảm biến hợp lệ. Giữ riêng thứ tự nhân, chia khi chuyển bộ.

**Tác động của T11.** Trên chuỗi giả 7 ngày, lệnh trùng từng nền. Kiểm thêm 6 trường hợp khởi tạo phòng đã được nhận diện trống. Trên cả 3 nền, lúc 14h thứ Hai T11 nới 1,5 K và lệnh thực sự khác nền. Cùng tình huống lúc 14h thứ Sáu, T11 giữ nguyên lệnh nền. Cả hai trường hợp đều khớp notebook. Phép kiểm chứng giới hạn trong tập đầu vào đã chạy.

## Truy vết điểm

- Chủ dự án xác nhận bài 59840485 đạt 0.00934, trạng thái COMPLETE, bằng ảnh Kaggle. Bài A và D1 theo [sổ dev14](../v23c/kaggle.csv) và biên nhận cục bộ. Early15 theo [T14](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/4fd342c/reports/t14/README.md).
- Ngày 14/12/2026, [Kaggle](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/submissions) xác nhận bài **59853340** (v23d H2, phiên bản 1) có trạng thái **COMPLETE** và điểm public **0.00935**.
- **Bài 59853340 dùng tệp nào vẫn chưa xác định.** Đã tìm theo mã bài trong báo cáo, sổ điểm, biên nhận Git và tệp kết quả cục bộ. Không có biên nhận gắn mã này với tên tệp, SHA-256 hay phiên notebook cụ thể. Khớp lệnh không cho phép suy ra tệp đã nộp.
- Đối chiếu [K2](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/db53c1a/reports/tracks/t10_k2p2t11.json) và [phép đo hồi phục](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/05769d6/reports/tracks/t11_recovery.md). Hai tòa 1017, 1011 từng tham gia chọn bộ ấm T6. Mốc 10 ngày chỉ áp dụng cho nền v6.
- Chưa chạy bộ P2, dựng lại notebook qua môi trường P2 hoặc đo điểm mô phỏng. Công cụ dựng cũ còn cần notebook Hot Loop bên ngoài kho. Chỉ kiểm tra đường dẫn đích và khả năng ghép, biên dịch, nạp các mô-đun policy. Chưa truy vấn tài khoản hay nộp Kaggle.
