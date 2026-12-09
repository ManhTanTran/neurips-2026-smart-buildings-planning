# Pilot v3 CMA + P4.5 mức 3 K

A là notebook v3 CMA đã chấm Kaggle 0.00944. SHA-256 `46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b`. B ghép `V3Occupancy3K` và `P45Detector` (kế thừa `GuardedOccupancyPolicy`) từ checkpoint `8561643238fc2b166e695aafc13d0bd425e51874cdcb71d4401e3df753b14b60`.

Detector cập nhật từ đầu lượt, chờ tới t+3, chỉ nới trong 13:00–19:00 và có sàn 278 K. Tổng người tăng đúng 13:00 vẫn hợp lệ. Tăng sau mốc này vô hiệu hóa detector đến hết lượt. Mỗi bước chọn lại theo lợi ích của P4.5. Khi v3 đã nhả, lấy mép thấp hơn và mép cao hơn giữa hai dải, tính dải 3 K từ dải tiện nghi trước nhả. Quy tắc này không cộng thêm 3 K lên dải v3 đã nới.

Seed chung 71002. Mốc tách đêm và sáng là 05:00. Ngưỡng đổi lệnh liên tục là 1e-05 ở đơn vị chuẩn hóa. Điểm là tổng các bước gốc trong cửa sổ, với trọng số tiện nghi 0,6, năng lượng và carbon mỗi phần 0,2.

| Ca | Bước đổi lệnh khi phát lại | Δ chiều | Δ đêm | Δ sáng | Δ cả cửa sổ | Δ tiện nghi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| building_train_8/phoenix_4 | 153 | -0.20452280 | +0.00000000 | +0.11910232 | -0.08542048 | +0.06143077 |
| building_train_8/atlanta_1 | 174 | +0.00009168 | +0.00000000 | +0.00254702 | +0.00263870 | -0.00000031 |
| Trung bình | 163.5 | -0.10221556 | +0.00000000 | +0.06082467 | -0.04139089 | +0.03071523 |

## building_train_8/phoenix_4

Cửa sổ 2023-06-05T13:00:00 đến trước 2023-06-06T13:00:00, 288 bước. Action tắt P4.5 khớp A từng byte qua 660 bước.

Detector chọn 920 phòng–bước. Dải đổi ở 920 phòng–bước được chọn thêm và 0 phòng–bước v3 đã nhả rồi nới thêm ít nhất một mép. 0 phòng–bước được chọn mà dải giữ nguyên. Thời gian xử lý trung bình 3.15 ms/bước, p95 7.66 ms/bước.

| Thiết bị | Số lệnh đổi | Ví dụ có độ lệch lớn nhất |
| --- | ---: | --- |
| van gió | 3817 | 2023-06-06T08:15:00 · VAV_7 · 10 → 100 % |
| nhiệt độ gió cấp | 94 | 2023-06-05T18:10:00 · ahs · 285 → 305 K |
| áp suất AHU | 203 | 2023-06-05T18:35:00 · ahs · 200 → 2000 Pa |
| bật/tắt thiết bị | 3 | 2023-06-05T18:10:00 · ahs · 1 → 0 chuẩn hóa |

| Đoạn | Δ tiện nghi | Δ năng lượng | Δ carbon | Δ tổng |
| --- | ---: | ---: | ---: | ---: |
| Chiều | +0.06143417 | -0.21637161 | -0.04958536 | -0.20452280 |
| Đêm | +0.00000000 | +0.00000000 | +0.00000000 | +0.00000000 |
| Sáng | -0.00000340 | +0.09739437 | +0.02171135 | +0.11910232 |
| Toàn cửa sổ | +0.06143077 | -0.11897724 | -0.02787400 | -0.08542048 |

Δ tương đối cả cửa sổ -2.492%. Phần tiết kiệm chiều bị trả lại 58.23%.

## building_train_8/atlanta_1

Cửa sổ 2023-01-23T13:00:00 đến trước 2023-01-24T13:00:00, 288 bước. Action tắt P4.5 khớp A từng byte qua 660 bước.

Detector chọn 420 phòng–bước. Dải đổi ở 270 phòng–bước được chọn thêm và 0 phòng–bước v3 đã nhả rồi nới thêm ít nhất một mép. 150 phòng–bước được chọn mà dải giữ nguyên. Thời gian xử lý trung bình 2.70 ms/bước, p95 6.51 ms/bước.

| Thiết bị | Số lệnh đổi | Ví dụ có độ lệch lớn nhất |
| --- | ---: | --- |
| van sưởi | 1949 | 2023-01-23T16:50:00 · VAV_12 · 0 → 100 % |
| áp suất bơm | 136 | 2023-01-24T12:55:00 · hws · 0.00264406 → 20 bar |
| van gió | 1013 | 2023-01-23T17:20:00 · VAV_12 · 10 → 100 % |
| nhiệt độ gió cấp | 78 | 2023-01-23T16:20:00 · ahs · 292 → 294 K |
| áp suất AHU | 152 | 2023-01-24T09:20:00 · ahs · 200 → 2000 Pa |
| nhiệt độ nước nóng | 123 | 2023-01-23T16:40:00 · hws · 337.93 → 349.967 K |

| Đoạn | Δ tiện nghi | Δ năng lượng | Δ carbon | Δ tổng |
| --- | ---: | ---: | ---: | ---: |
| Chiều | -0.00000031 | +0.00034210 | -0.00025012 | +0.00009168 |
| Đêm | +0.00000000 | +0.00000000 | +0.00000000 | +0.00000000 |
| Sáng | +0.00000000 | +0.00067063 | +0.00187640 | +0.00254702 |
| Toàn cửa sổ | -0.00000031 | +0.00101273 | +0.00162628 | +0.00263870 |

Δ tương đối cả cửa sổ +0.299%. Chiều không có phần tiết kiệm để tính tỷ lệ trả lại.

## Quyết định

- Lệnh đổi có ý nghĩa và kiểm tra tắt/reset đạt — Đạt.
- Điểm trung bình hai cửa sổ giảm — Đạt.
- Giới hạn hồi quy từng ca và tỷ lệ phạt tiện nghi đạt — Trượt.

Điểm trung bình cả cửa sổ từ 2.15416771 xuống 2.11277682 (-1.921%). Mức tăng tương đối lớn nhất của từng ca là 0.299%. Tiết kiệm năng lượng và carbon trung bình 0.07210612. Phần phạt tiện nghi tăng 0.03071523. Tỷ lệ phạt trên phần tiết kiệm là 42.60%, so với trần 25%.

- Dừng trước đóng gói và nộp theo các điều kiện đã khóa.

Pilot gồm hai ca ghép cặp. Kết quả mô tả hai cửa sổ này.
