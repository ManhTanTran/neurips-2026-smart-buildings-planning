# T12 · P0 · Hồi nhiệt ở 1015 / Minneapolis 2

**Phòng 27 lạnh dai dẳng nhất. Phòng 19 chịu phạt nhiều nhất.** Sáu phòng 19, 27, 40, 30, 17 và 32 chiếm 82,51% phạt tiện nghi 06–10 của v23c. Nhóm a giảm phạt sáng 13,42% nhưng vẫn có 28/344 lượt phòng–buổi chưa đạt ngưỡng ổn định trước 10 giờ, bằng v23c.

## Phạm vi và cách đo

[Kaggle CPU riêng tư, phiên bản 1](https://www.kaggle.com/code/tantranmanh/t12-p0-cpu/versions/1) hoàn tất ngày 14/12/2026. Hai seed 73001, 73002, mỗi seed chạy v23c và a trong 7 ngày. Nhóm a chỉ trả LEAD_BASE_HOURS và LEAD_HOURS_PER_K về v6. Bốn lượt thử 4 bước đã đạt trước khi chạy dài. Đối chiếu lệnh, quan sát đầu, số người từng phòng và điểm với ABCD. Đã kiểm tra 346.752 dòng, gồm 43 phòng × 2.016 bước × 4 lượt. Không sửa controller, không chạy simulator trên máy.

Phân tích hồi nhiệt lấy bốn ngày có người 21–24/02/2023, mỗi ngày với hai seed. Tám buổi mỗi nhánh dùng chung thời tiết giữa các seed. Giờ đo reward muộn hơn lệnh 5 phút. Mọi khung lấy mốc đầu, loại mốc cuối. Ngưỡng sưởi buổi sáng là 294 K. Phòng trống vẫn tính vào độ trễ và sai số, chỉ phòng có người góp phạt.

Thời gian chờ tính từ 06:00 tới mẫu đầu tiên trong ba mẫu liên tiếp đạt ngưỡng sưởi trước 10:00. Đây là quy ước phân tích. Nếu chưa đạt, ghi 240 phút và đánh dấu censored. Trung bình bị chặn ở 240 phút, không suy ra thời điểm hồi phục thực tế sau 10:00. Phạt tính theo µđ, tức một phần triệu điểm tuần, tổng phạt có trọng số chia 2.016 rồi lấy trung bình hai seed.

## Các phòng cần chú ý

Mỗi cặp số theo thứ tự v23c / a. Thiếu nhiệt là trung bình tại 06:00. Phạt tính trong 06–10.

| Phòng | Thiếu nhiệt (K) | Chờ có giới hạn (phút) | Số buổi chưa đạt trên 8 | Phạt (µđ) |
|---|---:|---:|---:|---:|
| 27 | 3,81 / 3,64 | 240 / 240 | 8 / 8 | 331,36 / 315,04 |
| 32 | 1,71 / 1,57 | 182,5 / 165,6 | 4 / 4 | 135,39 / 121,49 |
| 19 | 2,93 / 2,67 | 164,4 / 151,9 | 4 / 4 | 443,93 / 403,55 |
| 40 | 2,27 / 2,06 | 156,9 / 147,5 | 4 / 4 | 306,26 / 265,96 |
| 30 | 2,22 / 1,98 | 138,1 / 137,5 | 4 / 4 | 302,96 / 275,06 |
| 17 | 2,40 / 2,10 | 135 / 127,5 | 4 / 4 | 151,37 / 130,14 |
| 23 | 1,67 / 1,48 | 106,3 / 98,8 | 0 / 0 | 134,42 / 112,02 |
| 29 | 1,04 / 0,91 | 54,4 / 46,9 | 0 / 0 | 4,54 / 2,27 |

- **27** dưới ngưỡng cả 384 lần đo buổi sáng ở mỗi nhánh. Mở rộng đến 19:00, v23c vẫn lạnh 1.248/1.248 mẫu, a lạnh 1.244/1.248. Ngày 21/02 v23c chỉ lên tới khoảng 292,88 K. Nhóm a giảm thiếu nhiệt nhưng khó giải thích vấn đề này chỉ bằng thời điểm khởi động.
- **19 và 40** giảm phạt nhiều nhất khi trả nhóm a, lần lượt 40,38 và 40,30 µđ. Các phòng 19, 40, 30 đều có 4 buổi mỗi nhánh đạt ngưỡng rồi lại xuống dưới ngưỡng trước 10:00.
- **29** lúc 06:00 ngày 21/02 thực sự lạnh. v23c đo 291,442 K, a đo 291,938 K. Hai seed này đều không có người trong phòng lúc đó. Không suy diễn về phân bố người ở seed khác.
- Toàn tòa, số lượt phòng–buổi lạnh lúc 06:00 giảm từ 108 xuống 104 trên 344. Thời gian chờ trung bình có giới hạn giảm từ 34,88 xuống 31,66 phút. Số lượt tái lạnh tăng từ 27 lên 29.

## Sai số dự báo và giới hạn thiết bị

Sai số bằng nhiệt độ đo cuối bước trừ dự báo 5 phút tính lại bằng mô hình policy với lệnh vừa chọn. Giá trị âm nghĩa là dự báo ấm hơn thực tế. Mỗi nhánh có 16.512 mẫu phòng trong 06–10.

| Chỉ số | v23c | a |
|---|---:|---:|
| Sai số tuyệt đối trung bình (K) | 0,01251 | 0,01204 |
| Phân vị 95% sai số tuyệt đối (K) | 0,03000 | 0,02985 |
| Sai số có dấu trung bình (K) | −0,00631 | −0,00623 |
| Sai số tuyệt đối trung bình khi lạnh (K) | 0,01912 | 0,01913 |
| Sai số tuyệt đối của ước lượng đầu bước (K) | 0,00553 | 0,00534 |
| Mẫu lạnh | 2.594 | 2.393 |
| Lạnh và van mở hết | 1.624 | 1.487 |
| Lạnh và cửa gió mở hết | 970 | 894 |
| Lạnh và cả hai mở hết | 0 | 0 |
| Tỷ trọng phạt khi van mở hết | 85,35% | 84,36% |

Mở hết được định nghĩa là độ mở từ 99,99%. Ở v23c, toàn bộ 2.594 mẫu lạnh có van hoặc cửa gió mở hết. Ở a có 12 mẫu lạnh mà cả hai chưa mở hết. Nước cấp khoảng 349,97 K ở các mẫu lạnh. Hệ số đáp ứng lưu lượng thấp nhất bằng 1, không thấy AHU cắt lưu lượng yêu cầu trong khung này. Độ mở tối đa cho thấy lệnh đã chạm giới hạn cục bộ, chưa chứng minh toàn hệ sưởi thiếu công suất.

- **17 và 19** có van mở ít nhất 95% ở mọi mẫu lạnh của v23c. Van chạm 99,99% ở 190/214 và 192/317 mẫu lạnh. MAE dự báo tương ứng 0,0267 và 0,0186 K.
- **32** có cửa gió mở hết ở 280/292 mẫu lạnh của v23c, van mở hết chỉ 12/292. Với a là 259/265 và 6/265. Cần phân biệt giới hạn cửa gió và giới hạn van.
- **27** có van mở hết trong 192 mẫu và cửa gió mở hết trong 192 mẫu còn lại, giống nhau ở cả hai nhánh. Công suất nhiệt HVAC trung bình 06–10 là 22,76 kW ở v23c và 22,46 kW ở a. Sai số tuyệt đối chỉ 0,0134 và 0,0132 K. Sai số một bước nhỏ so với mức thiếu nhiệt nhiều kelvin, nhưng không đánh giá được dự báo nhiều bước.

## Hiệu quả theo seed

| Seed | Phạt 06–10 v23c | Phạt 06–10 a | Giảm phạt sáng | Giảm phạt tuần | Tăng năng lượng + carbon tuần | Lợi ích điểm tuần |
|---|---:|---:|---:|---:|---:|---:|
| 73001 | 1.441,91 | 1.201,48 | 240,43 | 320,72 | 328,50 | −7,78 |
| 73002 | 2.609,14 | 2.305,85 | 303,29 | 368,85 | 338,23 | +30,61 |

Tất cả theo µđ. Lợi ích dương là a tốt hơn. Phạt do quá nóng chỉ 0,078 µđ ở v23c và 0,112 µđ ở a, trung bình hai seed trong 06–10. [Đối chiếu thành phần tuần](../hieu_reward_micro.csv). Kết quả cho thấy nhóm a giúp giảm lạnh nhưng chi phí tăng có thể vượt phần phạt tiết kiệm. Hai seed ở cùng tòa chưa đủ để kết luận hiệu quả trên tập khác.

## Dữ liệu

[Tổng hợp 43 phòng](so_sanh_43_phong.csv) · [Theo ngày và seed](theo_ngay.csv) · [Dấu hiệu bão hòa](bao_hoa.csv) · [Chỉ các mẫu lạnh](khi_lanh.csv) · [Theo khung giờ](theo_khung.csv) · [Kiểm tra 06–19](ca_ngay.csv) · [Mã phân tích](../analyse_p0.py).

Các CSV có cột penalty tính bằng µđ. Bảng gộp hai seed lấy trung bình phạt, các cột số mẫu cộng cả hai seed. Dữ liệu gốc trong experiments/T12-P0/results. Đã dừng ở P0.
