# HBD — Lỗi tiện nghi ở Phoenix

## Tái hiện

Ca `building_0610/phoenix_7`, seed 71004, cho điểm HBD 0.01027010, cao hơn ColdTank 5,988%. Phạt tiện nghi tăng từ 0.00005385 lên 0.00109287 mỗi bước trong 30 ngày. Chạy lại 804 bước đầu với HBD và khớp toàn bộ điểm thành phần cùng tổng người của đoạn đã chấm. Đoạn này gồm buổi làm việc đầu tiên có phạt và 40 phòng.

| Phòng hoặc khung giờ ở ngày thứ 3 | Tổng phạt tiện nghi trong đoạn chạy |
| --- | ---: |
| `room_25` | 2,51151 |
| `room_33` | 0,21256 |
| `room_2` | 0,12978 |
| 15:00–16:00, cả tòa | 0,24761 |
| 16:00–17:00, cả tòa | 0,30598 |
| 17:00–18:00, cả tòa | 0,39875 |
| 18:00–19:00, cả tòa | 0,60679 |

## Nguyên nhân quan sát được

`room_25` chiếm 87,3% phạt tiện nghi trong đoạn chạy. Lúc 18:45, phòng có một người, nhiệt độ thật 299,407 K và dự báo 299,411 K, trong khi mép tiện nghi là 297 K. HBD ra lệnh gió cấp 285 K và van gió mở hết. HBD chọn áp suất 450 Pa trên lưới cho phép đến 2.000 Pa. Tất cả phạt trong đoạn là do phòng nóng. Các phòng đang được nhả nhiệt và các phòng có AHU tắt đóng góp 0 vào khoản phạt này.

## Bản sửa đang thử

Lớp `HbdCoolingPressure` giữ bộ điều phối HBD và thử lại trên các mức áp suất cao hơn khi phòng đang được giữ tiện nghi, nhiệt độ đo và dự báo đều vượt mép trên ít nhất 0,25 K, van gió đã bão hòa và lệnh nhiệt độ cấp đã ở mức thấp nhất. Lệnh thay thế phải tăng công suất làm mát ước tính tại các phòng kích hoạt. Bản gốc được giữ nếu bộ điều phối không tìm được lệnh đáp ứng.

### Kiểm tra hồi quy 804 bước

Hai lượt khớp quan sát đầu, lịch người và khung giờ. Chốt áp suất thay đổi lệnh trong 211 lượt AHU theo bước. Bảng ghi tổng điểm từng thành phần trong đoạn đã tái hiện.

| Chỉ số | HBD | HBD có chốt | Mức đổi |
| --- | ---: | ---: | ---: |
| Tổng điểm | 10,99720 | 9,68181 | −11,961% |
| Phạt tiện nghi | 2,87675 | 1,00184 | −65,175% |
| Năng lượng | 6,58386 | 7,03797 | +6,897% |
| Carbon | 1,53660 | 1,64200 | +6,859% |
| Đỉnh nhiệt `room_25` khi có người | 299,43 K | 298,34 K | −1,08 K |

Trên năm cặp sàng lọc 1.440 bước, thay đổi điểm theo khí hậu nằm trong ±0,0000001%. Các điểm thành phần trùng nhau tới độ chính xác đo. [Báo cáo sàng lọc](phoenix-guard-screen.md)

### Thu hẹp điều kiện kích hoạt

Chốt đầu tiên được dừng sau 3 cặp phát triển. Hai cặp Atlanta giảm điểm và `building_0700/minneapolis_4` tăng 0,00000547 điểm (+0,056%). Biến thể tiếp theo yêu cầu nhiệt độ đo và dự báo vượt mép trên ít nhất 0,75 K trong ba bước liên tiếp. Điều kiện van bão hòa và gió cấp ở mức thấp nhất vẫn áp dụng tại bước điều khiển. Nhánh thu hẹp được kiểm tra trước trên đoạn lỗi Phoenix và cặp Minneapolis vừa tăng điểm.

Trên cùng đoạn Phoenix 804 bước, bản thu hẹp giảm tổng điểm **10,067%** và phạt tiện nghi **51,759%** so với HBD gốc. Chốt thay đổi lệnh trong 105 lượt AHU theo bước. Chi phí năng lượng tăng 4,702% và carbon tăng 4,708%.

Trên hai lượt 30 ngày, bản thu hẹp giảm điểm Phoenix **3,379%** và phạt tiện nghi **46,637%**. Cặp Minneapolis vẫn tăng **0,007%**, với một lượt AHU kích hoạt. Bản tiếp theo yêu cầu cả quá nhiệt từ 1 K và bão hòa làm mát kéo dài đủ sáu bước liên tiếp trước khi tăng áp suất.

Bản yêu cầu sáu bước giảm điểm Phoenix **2,349%**, giảm phạt tiện nghi **32,618%** và cho lệnh khớp từng byte tại `building_0700/minneapolis_4`. Ở `building_0601/minneapolis_4`, điểm tăng 0,00000434. Chênh lệch bắt đầu lúc 06:30 với gió ngoài khoảng 290 K. Bản thử tiếp theo chỉ kích hoạt nếu gió ngoài đo được nóng hơn mép tiện nghi ít nhất 2 K. Điều kiện này nhắm tới đỉnh tải chiều và tránh tăng áp suất trong hồi phục sáng khi gió ngoài còn mát.

Bản có điều kiện gió ngoài giảm tổng điểm **7,338%** và phạt tiện nghi **35,738%** trên đoạn Phoenix 804 bước. Tại 18:45, nhiệt độ ngoài đo được là 302,70 K. Lượt kiểm tra 14 cặp dùng đúng cấu hình này, với seed 71004 và 8.640 bước mỗi lượt.

## Kiểm tra 14 cặp phát triển

Ca Phoenix đổi điểm -1.662%, phạt tiện nghi -22.720%. Mức đổi điểm trung bình trên 14 cặp là -0.185% so với HBD.

0/13 cặp còn lại có điểm tăng quá sai số đo 0,00000001 điểm. Bản sửa **đạt** điều kiện hồi quy.

[Điểm từng cặp](phoenix-guard-dev.md)

Điểm trung bình bản sửa là 0.00937526, cao hơn ColdTank khoảng 0,090% trên cùng 14 cặp. Cả nhánh HBD có chốt và nhánh HBD + P6 có chốt đều khớp lệnh từng byte giữa mã nguồn và mã trong notebook thử trên 2.016 bước của tòa 43 phòng.
