# T11 · Phòng trống buổi chiều trên nền v6 Rule

**Kaggle CPU ngày 13/12/2026** · [Phiên bản 1](https://www.kaggle.com/code/tantranmanh/t11-occupancy-v6-ab/versions/1) đã hoàn tất 16/16 lượt. T11 đạt điều kiện sàng lọc, giảm **0,2305%** trên 8 ca. Nhánh `track/t11-occupancy` tách khỏi thử nghiệm nhìn trước ở `track/t11`. Mã nền lấy từ `main` tại `f26f181`.

## Kết quả thực nghiệm

Điểm càng thấp càng tốt. Trung bình v6 là **0.01440787**, T11 là **0.01437466**. T11 thắng 7 ca và hòa 1 ca. Điểm này thuộc bộ thử sáu ngày trên tám tòa tổng hợp, seed 74111. Chưa có điểm leaderboard cho T11.

| Khí hậu | Ca thứ nhất | Ca thứ hai | Δ điểm gộp |
|---|---:|---:|---:|
| Atlanta | atlanta_6 −0,2815% | atlanta_3 −0,3123% | −0,2923% |
| Phoenix | phoenix_5 −0,1593% | phoenix_3 −0,2779% | −0,2057% |
| Singapore | singapore_1 −0,2423% | singapore_4 −0,6698% | −0,5597% |
| Fairbanks | fairbanks_2 0,0000% | fairbanks_1 −0,0609% | −0,0426% |

Tỷ lệ gộp tính từ tổng điểm B chia tổng điểm A rồi trừ 1. Điểm năng lượng giảm 0,00002537 mỗi bước, carbon giảm 0,00000760 và phạt tiện nghi giảm 0,00000024. Trong 7.714 lượt phòng được nới ở 1.356 bước, nhãn thật không ghi nhận phòng nào còn người. Tính cả ảnh hưởng sau can thiệp, hai nhánh có 4.781 bước khác lệnh. Fairbanks 2 không kích hoạt.

### Ảnh hưởng của mốc kết thúc

| Khoảng đo | Thay đổi tổng điểm B trừ A |
|---|---:|
| Trước can thiệp | 0,000000 |
| Bốn buổi chiều | −0,388142 |
| Bốn buổi tối và đêm | −0,000020 |
| Bốn buổi sáng hồi phục | +0,182542 |
| 13h thứ Sáu đến 06h thứ Bảy | −0,253382 |

Nếu chốt từ đầu lượt đến 13h thứ Sáu, T11 giảm **0,1115%** và độ lệch nhiệt độ phòng lớn nhất giữa hai nhánh dưới 0,05 K ở cả tám ca. Giai đoạn sau mốc này chiếm **55,2%** tổng lợi ích dù đã ngừng nới từ tối thứ Năm. Tới 06h thứ Bảy, bồn nước không lệch, nhưng ba ca còn chênh nhiệt độ phòng trên 0,1 K. Mức chênh lớn nhất của phoenix_5 là 0,642 K, phoenix_3 là 0,650 K và singapore_4 là 1,033 K.

Riêng singapore_4 đóng góp **54,6%** lợi ích toàn kỳ. Nếu bỏ ca này, bảy ca còn lại vẫn giảm 0,1289%. Các phép tính theo mốc sớm và bỏ ca là phân tích bổ sung sau khi biết kết quả. Nên kiểm tra lại trên seed mới và cửa sổ dài hơn trước khi dùng T11 làm nền.

### Đối chiếu kết quả

Đã tải đủ JSON (ngoài kho, `experiments/energy/t11-occupancy-kaggle/output-v1/t11_occupancy_result.json`), CSV theo ca (ngoài kho, `experiments/energy/t11-occupancy-kaggle/output-v1/t11_occupancy_cases.csv`), CSV theo giai đoạn (ngoài kho, `experiments/energy/t11-occupancy-kaggle/output-v1/t11_occupancy_phases.csv`) và checkpoint (ngoài kho, `experiments/energy/t11-occupancy-kaggle/output-v1/t11_occupancy_checkpoint.zip`). Đã xác minh SHA-256, quan sát đầu, chuỗi người theo phòng, lệnh và điểm trước lần nới đầu tiên. Tính lại từ 16 biên nhận khớp JSON và cả hai bảng CSV. Toàn bộ mô phỏng diễn ra trên Kaggle CPU.

SHA-256 checkpoint `29a41c3d659e76d17ca58b6c8372d4c8a6f7130e71cb31367cea46bfb73d7d43`.

## Chạy trên Kaggle

1. Nhập [t11_occupancy_kaggle.ipynb](../../notebooks/t11_occupancy_kaggle.ipynb) vào một notebook Kaggle riêng tư. Chọn CPU, bật Internet để cài thư viện, chọn **Save & Run All**. Gói đã nhúng 8 kịch bản, starter-kit và mã chạy. Lần đầu không cần Dataset.
2. Phiên chạy tối đa hai tòa cùng lúc, dừng trước mốc 8 giờ. Nếu thiếu RAM, đặt `WORKERS = 1`. Khi cần tiếp tục, gắn riêng checkpoint mới nhất qua Add Input. Có thể gắn ZIP hoặc thư mục Kaggle đã giải nén. Mỗi lượt A hoặc B đã hoàn tất được khôi phục riêng.
3. Tải bốn tệp `t11_occupancy_result.json`, `t11_occupancy_cases.csv`, `t11_occupancy_phases.csv` và `t11_occupancy_checkpoint.zip`. Chỉ kết luận khi `complete = true`. Notebook này không nộp bài lên bảng xếp hạng.

## Thiết kế

A giữ v6 Rule. B dùng [T11OccupancyPolicy](../../hvac/policies/t11_occupancy/policy.py). Khi v6 bỏ qua cả lượt giảm tổng người, T11 ghi riêng tín hiệu rõ. Ở sáu bước trước, biên độ tín hiệu phải dưới 0,30. Số phòng khả nghi có tín hiệu từ 0,50 không được vượt số người vừa rời tòa. Mỗi phòng có tín hiệu trong khoảng 0,85 đến 1,15 được cộng một lượt. Tổng lượt của hai bộ đếm phải bằng sức chứa ước tính và v6 chưa nhả phòng đó.

B chỉ tăng biên trên của HBD thêm 0,5 K từ 13h đến trước 19h khi quan sát còn ít nhất 5 người. Lệnh gốc phải đang cấp gió lạnh trên sàn mở van 10% và không sưởi. HBD tính lại lệnh cho cả AHU. T11 chỉ dùng quan sát và metadata. Nhãn thật theo phòng dùng sau lệnh để chấm. Nới một phòng có thể thay đổi lệnh các phòng khác cùng AHU.

Mỗi nhánh chạy 1.728 bước, seed người 74111. Tám tòa tổng hợp dùng [manifest T6](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/cf915026bc3fc35568776eeb048593dc56d73d80/reports/tracks/t6_synthetic_manifest.json), khác sáu tòa của bộ log phát lại. Các ca thuộc nhóm dò T10, tránh dùng làm kiểm định độc lập cho T10. Kịch bản được giữ nguyên ngoài đường dẫn di động và seed người. Cấu hình hai nhánh giống nhau.

| Khí hậu | Ca 1 | Ca 2 |
|---|---|---|
| Atlanta | 1027 / atlanta_6 | 1012 / atlanta_3 |
| Phoenix | 1025 / phoenix_5 | 1010 / phoenix_3 |
| Singapore | 1005 / singapore_1 | 1018 / singapore_4 |
| Fairbanks | 1008 / fairbanks_2 | 1014 / fairbanks_1 |

Bật can thiệp vào bốn buổi chiều từ thứ Hai đến thứ Năm. So điểm trung bình của toàn bộ khoảng từ 06h Chủ nhật tới 06h thứ Bảy. CSV theo giai đoạn tách phần trước can thiệp, bốn cửa sổ 13h–13h hôm sau và phần sau 13h thứ Sáu. Cộng `delta_score_sum` khi so các khoảng dài ngắn khác nhau. Kiểm tra thêm độ lệch nhiệt bồn và phòng lớn nhất lúc 13h thứ Sáu và 06h thứ Bảy. Cột `residual_cases` cảnh báo ca còn lệch hơn 0,1 K ở mốc cuối.

Mỗi cặp phải khớp SHA-256 quan sát đầu, tổng người và chuỗi người từng phòng, cùng lệnh và điểm trước lần nới đầu. Trong nhánh A, kiểm tra T11 tắt trên 576 quan sát đầu mỗi ca. Nếu T11 không kích hoạt, hai nhánh phải khớp suốt lượt.

**Điều kiện sàng lọc** · Điểm toàn kỳ giảm, năng lượng cộng carbon giảm, phạt tiện nghi tăng tối đa 25% phần tiết kiệm, không khí hậu nào xấu đi quá 0,5% và có lệnh thay đổi. Đọc thêm `B_relaxed_errors`, `B_few_people_comfort` và cảnh báo hồi phục trước khi quyết định. Đây là một seed trên tám tòa. Chưa thể suy ra điểm Kaggle public.

## Kiểm tra ngoại tuyến

Đã kiểm tra cấu trúc notebook, giải nén và SHA-256, 17 kiểm thử tự động, kết xuất báo cáo và tiếp tục checkpoint với dữ liệu giả. Không khởi động bộ mô phỏng trên máy.

| Nhóm log đã lưu | Lệnh khớp khi tắt | Lượt phòng trống nhận thêm đúng | Nhận nhầm thêm | Bước nới khi bật |
|---|---:|---:|---:|---:|
| 8 ca thăm dò | 6.240/6.240 | 5.220 | 0 | 437 |
| 4 ca kiểm tra | 3.120/3.120 | 3.831 | 0 | 288 |

Hai cột nhận diện dùng chuỗi v6 khi chỉ theo dõi tín hiệu. Cột cuối dùng lần phát lại riêng có bật T11 trên quan sát lưu sẵn. Số bước nới không đo mức tiết kiệm. [Nguồn log](../energy/world_model_preflush.md).

Tái lập từ gốc worktree với Python 3.12, NumPy và PyYAML, cộng pytest cho kiểm thử. Trỏ `$starter` đến checkout starter-kit 1fb7560, `$synthetic` đến thư mục `experiments/synthetic/t6` của T6 và `$traces` đến thư mục `traces-v2` của world-model-preflush. Bộ đóng gói đọc mã từ các commit T6 và T9 đã ghim.

```powershell
python -X utf8 -m tools.build_t11_occupancy --starter $starter --synthetic $synthetic
python -X utf8 -m pytest -q tests/hvac/test_t11_occupancy.py
python -X utf8 -m tools.replay_t11_occupancy --starter $starter --traces $traces
```

SHA-256 notebook `960a77725775e72093f915caac3171eed8fd2f6152ed34a57f4873f27ecd5738`.

SHA-256 manifest `aaaff43a9c3a2241dc4c9da524179c628b1f7beb9237e382a1593f4b3ae20757`.
