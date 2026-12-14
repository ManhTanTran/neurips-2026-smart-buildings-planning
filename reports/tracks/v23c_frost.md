# E · Chi phí sưởi đêm của v23c

**Giữ v23c nếu chỉ tối ưu điểm T6.** Mốc 5°C tăng điểm 3,43%, không thắng cặp nào. Đổi lại, trong 140 đêm đã đo, thời gian dưới 0°C giảm từ 487 xuống 0 phòng·giờ. Cả tuần vẫn còn 117,08 phòng·giờ dưới 0°C, tất cả vào ban ngày thứ Bảy, khi không người. Đây là phân tích độ nhạy. Không suy ra ngưỡng bắt buộc của BTC, an toàn đường ống hay kết quả public.

## Bằng chứng và cách đo

[Notebook Kaggle riêng tư, CPU, phiên 2](https://www.kaggle.com/code/nv101010/v23c-frost-cpu/versions/2) chạy starter 1fb75606d12e016463fbc63de704967c5b2bf9d5 với Python 3.12.13 và uv.lock. Phiên 1 nén nhầm thư mục nên ZIP rỗng. Phiên 2 sửa đường dẫn và kiểm tra ZIP, giữ nguyên mô phỏng. Δ xác nhận +0,000499646752719703 và ngoài sàng +0,0003744138213729939 khớp log v1. Không nộp bài.

Nền là hvac:v20 g01-02, public 0,00936 theo [biên nhận T6](t6.json). Tạo lớp con động như tune_v16, in và assert đủ 8 giá trị trên mỗi instance theo [policy.py](../../research/energy/v23c_frost/policy.py). T6 lưu 0,0145785855 theo trọng số mùa đông từ nền v20. Ở đây dùng trung bình đều 0,0145642243. Không có đủ điểm từng lượt v20 trong biên nhận để tính lại trọng số đó.

V20 → V6 (PreflushControl, RulePreflush) → V3 (CmaConstants) → V2 (chốt áp suất nóng) → ModularHbdPolicy. Gọi lịch và các override trước, giữ observer, lịch khởi động và điều khiển nước gốc. Chỉ khi ngoài giờ tiện nghi, trong 19–06h và quan sát số người bằng 0, lấy max giữa cận có sẵn và mốc thử. Nếu dự báo cân bằng một bước khi tắt thấp hơn mốc, cho phép dispatch ở nhóm cần nhiệt. Ưu tiên sưởi nếu có xung đột preflush. Không đọc tương lai. Cờ enabled=False khớp hành động nền trong thử nghiệm giả.

**Cả hai mốc thực tế là ngưỡng bật.** Mọi lần kích hoạt đều có engaged gốc tắt và cận gốc 8,85°C, không lần nào nâng hay hạ cận lúc bật. Mục tiêu mềm không đảm bảo nhiệt độ sàn. Với 5°C có 2.237 bước kích hoạt, 5.181 AHU-bước chạy, 5.689 phòng-bước yêu cầu và nhận lệnh coil. Bơm bật cùng nhiệt cấp mô hình dương ở 2.237 bước, 2.059 bước có công suất khí thực đo dương. Không quy toàn bộ khí ở các bước đó cho riêng can thiệp. Trên sàng, 5°C và 8°C lần lượt kích hoạt 494 và 933 bước, trong đó 412 và 774 bước có khí dương. Chỉ Fairbanks và Minneapolis kích hoạt.

## Điểm và chi phí

Mỗi lượt 2.016 bước 5 phút, tiến trình mới, reset môi trường, không giữ trạng thái. Sàng 1015/minneapolis_2, 1014/fairbanks_1, 1010/phoenix_3, 1011/singapore_3 seed 73001. Xác nhận 10 ca × 73001, 73002, dùng lại 8 lượt nền và 5°C từ sàng. Ngoài sàng loại đúng bốn cặp đã sàng, vẫn có ca trùng khác seed. 44 lượt duy nhất, 88.704 bước, 2.536 phòng-lượt. Ghép case, seed, steps, initial_sha, occupancy_sha. Điểm là trung bình đều abs(mean(reward)) từng lượt, thấp hơn tốt hơn. Thành phần đã nhân trọng số. Khí và điện là kWh trung bình mỗi lượt, điện gồm quạt, lạnh và bơm.

| Tập | Nhánh | Điểm | Δ | Năng lượng | Carbon | Tiện nghi | Khí | Điện |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sàng | v23c | 0,02168441 | — | 0,00861409 | 0,01225265 | 0,00081766 | 15003,82 | 2382,56 |
| Sàng | 5°C | 0,02268499 | +4,61% | 0,00891859 | 0,01298195 | 0,00078444 | 16027,79 | 2397,61 |
| Sàng | 8°C | 0,02296058 | +5,89% | 0,00897857 | 0,01314149 | 0,00084053 | 16252,17 | 2399,41 |
| Xác nhận | v23c | 0,01456422 | — | 0,00624935 | 0,00790440 | 0,00041048 | 9550,81 | 2545,21 |
| Xác nhận | 5°C | 0,01506387 | +3,43% | 0,00640552 | 0,00827941 | 0,00037895 | 10091,11 | 2554,93 |
| Ngoài sàng | v23c | 0,01278418 | — | 0,00565816 | 0,00681733 | 0,00030868 | 8187,56 | 2585,88 |
| Ngoài sàng | 5°C | 0,01315859 | +2,93% | 0,00577725 | 0,00710377 | 0,00027758 | 8606,95 | 2594,26 |

Δ sàng +0,00100058 và +0,00127618. Cả hai có 2 cặp bất biến, 2 xấu hơn. Xấu nhất 1014/fairbanks_1 seed 73001 tăng 0,00354104 và 0,00429736. Trên xác nhận, 12 cặp trùng action_sha, 8 xấu hơn. Ngoài sàng 10 bất biến, 6 xấu hơn, tệ nhất cùng ca seed 73002 tăng 0,00315301. Δ xác nhận gồm năng lượng +0,00015617, carbon +0,00037501, tiện nghi −0,00003153. Tăng 540,30 kWh khí và 9,72 kWh điện mỗi tuần mô phỏng.

## Nhiệt độ phòng thực đo

Từ zone_reward_infos sau bước, mốc thời gian là lúc bắt đầu bước. Mỗi ô ngưỡng ghi tổng K·giờ / phòng·giờ, tích phân thiếu hụt dương và chỉ báo dưới ngưỡng. Tmin là cực tiểu mọi phòng.

| Tập và thời gian | Nhánh | Tmin °C | Dưới 0°C | Dưới 5°C | Dưới 8°C |
|---|---|---:|---:|---:|---:|
| Sàng cả tuần | v23c | −20,02 | 1198,56 / 212,42 | 2757,13 / 461,08 | 4601,41 / 800,33 |
| Sàng cả tuần | 5°C | −14,05 | 221,27 / 56,25 | 725,02 / 160,83 | 1663,09 / 503,92 |
| Sàng cả tuần | 8°C | −13,87 | 200,89 / 51,42 | 672,28 / 150,33 | 1293,78 / 289,17 |
| Sàng đêm | v23c | −20,02 | 838,86 / 148,17 | 1863,10 / 302,75 | 3097,53 / 539,42 |
| Sàng đêm | 5°C | 1,37 | 0 / 0 | 2,66 / 5,25 | 325,97 / 238,42 |
| Sàng đêm | 8°C | 0,40 | 0 / 0 | 1,29 / 0,75 | 6,30 / 10,58 |
| Xác nhận cả tuần | v23c | −20,28 | 2733,16 / 619,08 | 8808,37 / 2101,08 | 17613,16 / 3967,92 |
| Xác nhận cả tuần | 5°C | −14,15 | 448,45 / 117,08 | 1828,17 / 538,17 | 6087,18 / 2609,42 |
| Xác nhận đêm | v23c | −20,28 | 2005,75 / 487,00 | 6635,25 / 1572,42 | 13096,70 / 2860,58 |
| Xác nhận đêm | 5°C | 1,24 | 0 / 0 | 7,31 / 14,25 | 1912,50 / 1493,33 |

Tmin 5°C cả tuần tại room_29, 1014/fairbanks_1 seed 73002 lúc 18h55 thứ Bảy. Thời gian âm còn lại thuộc 1014 và 1021, ngoài giờ can thiệp. Không thể xem sưởi đêm là bảo vệ cả ngày.

## Đêm ghép sáng sau và ngày trọn vẹn

Trung bình tổng −reward từng cửa sổ đủ trên xác nhận, kèm khí và điện kWh. Có 140 đêm và 140 sáng mỗi nhánh. Mỗi lượt bắt đầu 06h nên chỉ có 120 cặp đêm–sáng và 120 ngày lịch trọn mỗi nhánh. Không cộng các trung bình khác tập cửa sổ.

| Cửa sổ | Điểm nền → 5°C | Khí nền → 5°C | Điện nền → 5°C |
|---|---:|---:|---:|
| 19–06h | 0,78958 → 0,91569 | 346,45 → 408,85 | 20,17 → 21,41 |
| 06–10h | 1,50979 → 1,52492 | 494,08 → 507,05 | 113,12 → 113,34 |
| 19–10h | 2,68260 → 2,70104 | 980,63 → 995,51 | 155,52 → 155,99 |
| 00–24h | 4,89358 → 4,98403 | 1591,80 → 1642,97 | 424,20 → 425,21 |

Trên chính v23c, 06–10h chiếm trung bình 33,85% điểm từng lượt và 79,68% tổng phạt tiện nghi. Với 5°C, phạt tiện nghi trung bình mỗi sáng giảm 0,09419 xuống 0,08536 nhưng tổng điểm sáng tăng. Trên sàng, tổng điểm trung bình cặp đêm–sáng của nền, 5°C, 8°C lần lượt 4,01102 / 4,04979 / 4,07823, ngày trọn 7,28596 / 7,47820 / 7,55331.

## Tệp kiểm toán

Trong worktree, thư mục research/energy/v23c_frost/run/v2 chứa v23c_frost.zip, log Kaggle và audit.log. SHA-256 của ZIP là 7fdf1db825916fbf0aed3051e6d98dfd551981f4493e83a7fdc66246cd38d4c0. ZIP gồm summary.json, cases.csv, periods.csv, checkpoint JSON và CSV nén từng lượt. Gắn ZIP vào RESUME cùng phiên bản mã để tiếp tục. Chạy python audit.py run/v2/v23c_frost.zip từ thư mục nghiên cứu E để tạo audit/zones.csv từng phòng, cases.csv, periods.csv và paired_periods.csv với nền, nhánh thử và Δ từng cửa sổ. Lọc full=True cho cửa sổ đủ. Cột C_ trong periods.csv là Tmin từng phòng. Bản cục bộ run/ được bỏ qua trong Git.
