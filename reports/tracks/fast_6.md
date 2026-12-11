# Bộ sàng lọc fast_6

Mỗi ca chạy **1.440 bước 5 phút**, seed người **72001**. Nhóm mùa đông gồm Fairbanks và Minneapolis.

| Khí hậu | Cặp tòa / thời tiết | Nguồn |
| --- | --- | --- |
| Fairbanks | building_train_8/fairbanks_8 | starter-kit |
| Atlanta | building_train_8/atlanta_1 | starter-kit |
| Denver | building_train_8/denver_6 | starter-kit |
| Phoenix | building_train_8/phoenix_4 | starter-kit |
| Singapore | building_train_8/singapore_7 | starter-kit |
| Minneapolis | **building_0815/minneapolis_2** | P2, sinh ngày 12/12/2026 |

## Đối chiếu dải thời tiết Minneapolis

| Tập | Dải Minneapolis |
| --- | --- |
| starter-kit | 1, 2, 3, 4, 5, 6, 7, 8 |
| eval_suite | 1, 4, 7 |
| D5 | 7, 8 |
| dev_14 | 4 |
| Đủ điều kiện cho fast_6 | 2, 3, 5, 6 |

Danh sách eval_suite lấy từ biến ghép cặp `OOD_WEATHERS` của trình tạo chính thức trên nhánh nghiên cứu. Danh sách dev lấy tám cặp D2 trong split v2 và sáu cặp cố định trong `DEV_EXTRA`. Đối chiếu chỉ đọc mã dải và mã tòa. [Trình tạo eval_suite](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/b2598ab1393a0c5d476dbaf250dd0c52c183cce0/research/ood/prepare_ood_scenarios.py) · [Định nghĩa dev_14](../../research/occupancy/validate_recovery.py)

Xếp hạng theo nhiệt độ ngoài trời trung bình trong 120 giờ từ thời điểm bắt đầu của từng dải. Mỗi dải có 120 giá trị giờ.

| Dải đủ điều kiện | Bắt đầu | Trung bình (°C) | Thấp nhất (°C) |
| --- | --- | ---: | ---: |
| minneapolis_2 | 19/02/2023 06:00 | −8,74 | −21,7 |
| minneapolis_3 | 02/04/2023 06:00 | 1,18 | −5,6 |
| minneapolis_5 | 25/06/2023 06:00 | 19,29 | 10,6 |
| minneapolis_6 | 06/08/2023 06:00 | 22,00 | 13,9 |

`building_0815` có 21 phòng theo danh sách P2 và seed hình học 815. Seed nằm ngoài danh sách tòa dev, D5, dải OOD 500–599 và dải T6 1000–1031. Tạo ca bằng mô-đun `smart_buildings.run_scenario_generator` với YAML tòa P2 và preset `minneapolis_2` của starter-kit. Hai tệp hình học khớp SHA-256 với ca P2 `building_0815/fairbanks_8`. Cấu hình Gin giữ đường dẫn tuyệt đối dạng dấu gạch chéo của quy trình P2. Khi cần tái tạo ở máy khác, chạy trình tạo với YAML tòa và preset trong manifest cùng thư mục đầu ra của checkout đích. [Manifest và SHA-256 nguồn](../../experiments/occupancy/p2/scenarios/building_0815/minneapolis_2/manifest.json)

**Trace nền dùng chung** đang chờ commit `v6_preflush` trên `main` và đủ 4 GiB RAM trống. Dùng ca đã sinh trong worktree T1 làm nguồn chung. Lượt đo T1 sẽ lưu điểm từng bước tại `experiments/hvac/study/fast_6/v6/building_0815__minneapolis_2.npz` để các track tái sử dụng.
