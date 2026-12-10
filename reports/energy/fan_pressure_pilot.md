# Pilot v3 CMA với áp suất quạt trung gian

Pilot **đạt**. Điện quạt trung bình giảm từ 78,620875 xuống 78,080054 kWh/ca (0,688%). Điểm tổng trung bình giảm từ 0,00990642331 xuống 0,00990293018 (0,0353%). Cả ba ca đạt ngưỡng tiện nghi đã khóa. [Số liệu đầy đủ](../../experiments/energy/fan-pressure/results.json) · [Manifest khóa trước khi chạy](../../experiments/energy/fan-pressure/manifest.json)

## Phép thử ghép cặp

Đối chứng A là `energy-hbd-cma.ipynb` với bộ tham số `g04-06`. Khi lưới gốc chọn bật AHU ở mức áp suất cao hơn nấc thấp nhất, B thử đúng một điểm giữa nấc thắng và nấc liền dưới. B dùng cùng phép tính lưu lượng, damper, coil và chi phí với A ở nhiệt độ cấp và tỷ lệ hồi gió của điểm thắng. Lệnh gốc được ưu tiên khi hòa. Chốt Phoenix đánh giá điểm đã chọn và tìm mức áp suất cao hơn trên lưới gốc khi đủ điều kiện. Điều khiển điểm đặt nước tiếp tục dùng quy tắc v3.

Mỗi ca gồm 1.512 bước 300 giây từ Chủ nhật 06:00 đến thứ Sáu 12:00, bao gồm ngày làm việc và sáng phục hồi. A và B dùng cùng seed hiện diện 72001, cùng trạng thái đầu và có cùng chuỗi hiện diện theo phòng. B bật trong toàn cửa sổ. Ba ca có trọng số bằng nhau. Mã nguồn pilot chạy với starter-kit `1fb75606d12e016463fbc63de704967c5b2bf9d5`. [Mã chạy pilot](../../research/energy/run_fan_pressure_pilot.py)

Trace HBD nguyên bản dùng để chọn ca cơ hội. Tỷ trọng điện quạt trong ba thiết bị được ghi ở Atlanta là 93,59%, Fairbanks 88,05% và Phoenix 5,30%. Các bảng và tiêu chí bên dưới dùng sáu lượt vòng kín v3 thực tế.

## Điện và gas

Tích phân công suất bằng tổng W × 300 / 3.600.000. Điện lạnh lấy trị tuyệt đối công suất AHU theo cách tính reward. Gas dùng công suất quy đổi của simulator. Tất cả cột chênh lệch là B − A, đơn vị kWh.

| Ca | Quạt A | Quạt B | Δ quạt | Δ lạnh | Δ bơm | Δ gas |
|---|---:|---:|---:|---:|---:|---:|
| Atlanta 1 | 66,172074 | 66,137744 | −0,034331 | +0,000001222 | +0,000000001 | +0,000026 |
| Fairbanks 8 | 81,430078 | 80,054240 | −1,375838 | −0,000202079 | −0,001554014 | −0,326316 |
| Phoenix 4 | 88,260472 | 88,048178 | −0,212295 | −0,000022868 | 0,000000000 | 0,000000 |
| Trung bình | 78,620875 | 78,080054 | −0,540821 | −0,000074575 | −0,000518004 | −0,108763 |

Fairbanks đóng góp phần lớn mức giảm điện quạt và giảm thêm 0,326316 kWh gas. Atlanta tăng 0,000026 kWh gas và khoảng 0,0000012 kWh điện lạnh.

## Điểm có trọng số

Điểm thấp hơn là tốt hơn. Dùng trung bình theo bước của âm reward và ba thành phần đã nhân trọng số tiện nghi 0,6, năng lượng 0,2 và carbon 0,2.

| Ca | Tổng A | Tổng B | Δ tổng | Δ tiện nghi | Δ năng lượng | Δ carbon |
|---|---:|---:|---:|---:|---:|---:|
| Atlanta 1 | 0,00258227245 | 0,00258208211 | −1,903e−7 | −1,819e−11 | −1,540e−7 | −3,636e−8 |
| Fairbanks 8 | 0,01688591385 | 0,01687689025 | −9,024e−6 | +5,275e−10 | −6,857e−6 | −2,168e−6 |
| Phoenix 4 | 0,01025108364 | 0,01024981816 | −1,265e−6 | −4,372e−10 | −1,039e−6 | −2,259e−7 |
| Trung bình | 0,00990642331 | 0,00990293018 | −3,493e−6 | +2,404e−11 | −2,683e−6 | −8,100e−7 |

Fairbanks tăng phạt tiện nghi 5,275e−10 điểm/bước, dưới ngưỡng 1e−9. Atlanta và Phoenix đều giảm phạt tiện nghi.

## Lệnh tới thiết bị và chốt Phoenix

- Simulator nhận điểm giữa ở 90 lượt AHU trên 69 bước thời gian, gồm 3 lượt trên 3 bước ở Atlanta, 73 lượt trên 52 bước ở Fairbanks và 14 lượt trên 14 bước ở Phoenix. Ví dụ, tại bước 285 Fairbanks, `ahu_2` nhận đúng 525 Pa. Sai số lớn nhất từ điểm đặt tới lệnh đã mã hóa hoặc AHU đang chạy là 0,00003052 Pa, trong dung sai 0,001 Pa.
- Phòng nóng nhất Phoenix là `room_5`, đạt 304,5368 K (31,3868 °C) lúc 00:50 ngày 05/06 trên cả hai nhánh, cao hơn điểm đặt 6,5368 K. Lúc có người, đỉnh là 297,0266 K tại `room_9` lúc 12:30 ngày 07/06, cao hơn điểm đặt 0,0266 K, giống nhau ở A và B.
- Cửa sổ Phoenix có 0 lượt đủ chuỗi nóng và damper bão hòa để chốt tăng áp. Trong phép kiểm tra có kiểm soát theo manifest, chốt tăng từ 340 lên 800 Pa sau 6 bước bão hòa liên tiếp.
- Lệnh hợp lệ theo action spec qua cả sáu lượt. Tắt điểm giữa khớp từng byte với notebook A trên 9.072 quan sát. Reset B tái lập lệnh và nhật ký chốt trên 4.536 quan sát.

## Tiêu chí đã khóa

| Tiêu chí | Kết quả |
|---|---|
| Có lệnh áp suất trung gian sau chốt và tới AHU | Đạt, 90 lượt AHU |
| Điện quạt trung bình giảm hơn 1e−6 kWh | Đạt, giảm 0,540821 kWh/ca |
| Điểm trung bình giảm hơn 1e−9 điểm/bước | Đạt, giảm 3,493e−6 điểm/bước |
| Tăng phạt tiện nghi từng ca tối đa 1e−9 điểm/bước | Đạt, mức tăng lớn nhất 5,275e−10 |
| Chốt Phoenix còn hoạt động khi đủ điều kiện | Đạt trong phép kiểm tra có kiểm soát |

## Notebook và Kaggle

Kaggle chấm xong bài **#59625098**, notebook `v9_fan_pressure.ipynb` Version 1. Điểm công khai **0.00943** thấp hơn **0.00001 (0,106%)** so với v3 CMA **0.00944**. [Bài nộp](https://www.kaggle.com/code/tantranmanh/smart-buildings-v9-fan-pressure?scriptVersionId=380540428) · [Phiếu thử nghiệm và kiểm tra ngoại tuyến](../../docs/experiments/fan-pressure.md)
