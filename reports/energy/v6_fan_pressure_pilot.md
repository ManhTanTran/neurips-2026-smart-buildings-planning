# Pilot áp suất quạt trung gian trên v6 Rule

**Dừng trước khi nộp Kaggle.** Cả ba cặp hồi phục tại bước 1152. Trung bình ghép cặp B−A là **−0,1764085 kWh điện quạt/ca**, **−0,02986338 chi phí điện và gas/ca** và **−1,410978e−06 điểm chính thức/bước**. Điểm bù nhiệt bồn thay đổi −1,410978e−06 điểm/bước.

A chạy mã v6 Rule Version 2 của bài #59612289 (0.00941). B dùng đúng đề xuất điểm giữa từ v9 Version 1, trên nền A. Kaggle v9 đạt 0.00943 khi ghép với v3 CMA.

[Manifest khóa tại 8df522e](../../experiments/energy/v6-fan-pressure/manifest.json) · [Số liệu đầy đủ](../../experiments/energy/v6-fan-pressure/results.json) · [Mã trình chạy](../../research/energy/run_v6_fan_pressure_pilot.py)

## Thiết kế

Denver 6 đại diện ca có preflush, Fairbanks 8 có tải quạt và Phoenix 4 là đối chứng nóng cho chốt Phoenix. Cả ba thuộc building_train_8 công khai và có trọng số 1/3. Lịch người dùng seed 72001. Python và NumPy dùng seed 1701. Mỗi bước dài 300 giây. SHA-256 dữ liệu ca, trạng thái đầu và lịch người được kiểm tra trước khi tính chênh. Khoảng can thiệp kết thúc lúc 19:00 ngày thứ Ba ở bước 732. Qua hồi phục, hai nhánh đều dùng v6 Rule và tiếp tục preflush theo quy tắc sẵn có trên trạng thái riêng.

## Kết quả từng cặp

Các cột Δ là B−A qua bước 1152. Chi phí năng lượng và carbon trong điểm đều đã nhân trọng số chính thức. Cột Δ tiền ghi chi phí điện và gas theo đơn vị của simulator. Cột tổng là tổng âm reward của các bước.

| Ca | Quạt A kWh | Quạt B kWh | Δ quạt kWh | Δ tiền | Δ carbon kg | Điểm A/bước | Điểm B/bước | Δ điểm/bước | Tổng A | Tổng B | Δ tổng điểm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| building_train_8/denver_6 | 64,338215 | 64,338215 | 0 | 0 | 0 | 0,0036797047 | 0,0036797047 | 0 | 4,2390198 | 4,2390198 | 0 |
| building_train_8/fairbanks_8 | 51,480173 | 51,114045 | −0,3661283 | −0,06161713 | −0,03934854 | 0,013726093 | 0,013723136 | −2,956171e−06 | 15,812459 | 15,809053 | −0,003405509 |
| building_train_8/phoenix_4 | 59,590215 | 59,427117 | −0,1630972 | −0,02797301 | −0,01452809 | 0,0090172761 | 0,0090159994 | −1,276764e−06 | 10,387902 | 10,386431 | −0,001470832 |

| Ca | Δ tiện nghi/bước | Δ trong ca/bước | Δ giờ có người/bước | Δ điểm chi phí/bước | Δ điểm carbon/bước | Δ điểm bù bồn/bước |
|---|---:|---:|---:|---:|---:|---:|
| building_train_8/denver_6 | 0 | 0 | 0 | 0 | 0 | 0 |
| building_train_8/fairbanks_8 | +7,456337e−10 | +1,835406e−09 | +1,847247e−09 | −2,339338e−06 | −6,176278e−07 | −2,956171e−06 |
| building_train_8/phoenix_4 | −4,998836e−10 | −1,230483e−09 | −1,238421e−09 | −1,048415e−06 | −2,278365e−07 | −1,276764e−06 |

## Lệnh áp suất và preflush

Điểm giữa trực tiếp được tính khi áp suất đến đúng AHU trong 0,001 Pa và quạt AHU tiêu thụ hơn 0,001 W. Chênh áp vòng kín dùng lệnh và giá trị đo cùng vượt dung sai khi ít nhất một nhánh có tải. Chênh vòng kín gồm hệ quả của trạng thái tích lũy.

| Ca | Preflush A/B (bước) | Điểm giữa trực tiếp (bước / bước–AHU) | Chênh áp vòng kín khi can thiệp (bước) | Chênh áp vòng kín khi hồi phục (bước) | Tăng áp Phoenix A/B (bước, qua hạn chạy) |
|---|---:|---:|---:|---:|---:|
| building_train_8/denver_6 | 117 / 117 | 0 / 0 | 0 | 0 | 0 / 0 |
| building_train_8/fairbanks_8 | 0 / 0 | 13 / 20 | 13 | 0 | 0 / 0 |
| building_train_8/phoenix_4 | 0 / 0 | 10 / 10 | 10 | 0 | 0 / 0 |

- building_train_8/fairbanks_8, bước 282, `ahu_2` nhận 300 Pa, so với điểm giữa 300 Pa. Công suất quạt là 1496,2488 W.
- building_train_8/phoenix_4, bước 283, `ahu_2` nhận 230,00002 Pa, so với điểm giữa 230 Pa. Công suất quạt là 1070,7157 W.

| Thời điểm điểm giữa, tính theo bước–AHU | Denver | Fairbanks | Phoenix |
|---|---:|---:|---:|
| Cùng AHU đang preflush | 0 | 0 | 0 |
| Cùng bước preflush ở AHU khác | 0 | 0 | 0 |
| 02:30–06:00, bước đó không preflush | 0 | 17 | 4 |
| Trong ca sau preflush sáng đó | 0 | 0 | 0 |
| Trong ca không có preflush sáng đó | 0 | 3 | 6 |
| Ngoài các khung trên | 0 | 0 | 0 |

Giờ simulator của bước đầu–cuối trong ngày được ghi dưới đây. Số trong ngoặc là số bước.

| Ca và ngày | Preflush A | Preflush B | Điểm giữa B dưới tải |
|---|---|---|---|
| building_train_8/denver_6 · 2023-08-14 | 02:30–04:05 (14) | 02:30–04:05 (14) | — |
| building_train_8/denver_6 · 2023-08-15 | 02:30–05:25 (31) | 02:30–05:25 (31) | — |
| building_train_8/denver_6 · 2023-08-16 | 02:30–05:25 (36) | 02:30–05:25 (36) | — |
| building_train_8/denver_6 · 2023-08-17 | 02:30–05:25 (36) | 02:30–05:25 (36) | — |
| building_train_8/fairbanks_8 · 2023-10-23 | — | — | 05:25–06:15 (8) |
| building_train_8/fairbanks_8 · 2023-10-24 | — | — | 05:35–05:55 (5) |
| building_train_8/phoenix_4 · 2023-06-05 | — | — | 05:30–06:35 (9) |
| building_train_8/phoenix_4 · 2023-06-06 | — | — | 05:40–05:40 (1) |

## Hồi phục

Chọn mốc chung khi cả ba cặp đạt trong 12 bước cuối liên tiếp. Bảng ghi chênh lớn nhất trong 12 bước, cùng chênh điện quạt và điểm tính riêng đoạn hồi phục. Lưới nhiệt lấy max trên các ô sai phân và khối nhiệt bên trong.

| Ca | Bước cuối | Δ bồn max K (<0,10) | Δ zone max K (<0,10) | Δ lưới max K (<0,15) | Hồi phục | Δ quạt đoạn hồi phục kWh | Δ điểm đoạn hồi phục/bước |
|---|---:|---:|---:|---:|---|---:|---:|
| building_train_8/denver_6 | 1152 | 0 | 0 | 0 | Đạt | 0 | 0 |
| building_train_8/fairbanks_8 | 1152 | 0 | 6,1035156e−05 | 6,2058631e−05 | Đạt | −6,713867e−07 | +1,091116e−09 |
| building_train_8/phoenix_4 | 1152 | 0 | 6,1035156e−05 | 8,2499485e−05 | Đạt | −7,629395e−08 | −4,601177e−10 |

## Parity và quyết định

Mã nguồn mọi ô của notebook A trùng bản tải từ Kaggle Version 2. Kiểm action spec ở từng bước, so A với bản tải trong simulator và phát lại lệnh từng byte qua 12.096 quan sát của cả trace A lẫn B trước và sau reset. Khi tắt điểm giữa, cả hai policy cho cùng lệnh trên cùng quan sát. Khi phát lại B theo lịch bật/tắt của pilot, SHA-256 chuỗi lệnh khớp lượt chấm.

Replay chốt Phoenix ngoài lượt chấm, nhánh A tăng 340 → 800 Pa khi 1 zone nóng bão hòa.
Replay chốt Phoenix ngoài lượt chấm, nhánh B tăng 340 → 800 Pa khi 1 zone nóng bão hòa.

- Đạt — Denver A phát lệnh preflush.
- Đạt — Có lệnh điểm giữa tới AHU dưới tải.
- Đạt — Khớp byte khi tắt và sau reset, action spec và chốt ngoại lệ đạt.
- Đạt — Xác minh chốt Phoenix cả hai nhánh.
- Đạt — Cả ba ca hồi phục theo dung sai bồn, zone và lưới.
- Đạt — Điện quạt trung bình ghép cặp giảm.
- Đạt — Điểm chính thức trung bình ghép cặp giảm.
- Đạt — Điểm bù bồn trung bình ghép cặp giảm.
- Đạt — Điểm đo và bù bồn từng ca tăng tối đa 1%.
- **Trượt** — Tiện nghi từng ca đạt ba dung sai qua hồi phục.
- building_train_8/fairbanks_8, phạt tiện nghi trong ca tăng +1,835406e−09 điểm/bước so với dung sai 1e−09.
- building_train_8/fairbanks_8, phạt tiện nghi trong ca có người tăng +1,847247e−09 điểm/bước so với dung sai 1e−09.

Đã dừng ở pilot, trước bước đóng gói và nộp Kaggle.
