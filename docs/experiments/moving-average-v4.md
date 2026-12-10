# V4 + trung bình động phần dư nhiệt độ

Điều chỉnh dự báo bằng trung bình hai phần dư gần nhất, giới hạn 0,04 K. Đối chứng là v4, điểm Kaggle 0.00953. Ridge đã dừng ở bước ngoại tuyến vì trung bình động có sai số thấp hơn tại cả hai mép tiện nghi.

| Ngày | Phép thử | Kết quả |
|---|---|---|
| 10/12/2026 | Sàng lọc 5 cặp với v4 | Điểm trung bình giảm 0,013%. Phạt tiện nghi giảm 0,00000034. |
| 10/12/2026 | Dev 14/14 cặp với v4 | Điểm tăng từ 0.00921402 lên 0.00922386 (+0,107%). Phạt tiện nghi tăng 0,00000659. |

**Loại sau dev.** Mục tiêu giảm ít nhất 0,5%. Khoảng bootstrap 95% từ −0,013% đến +0,281% chứa 0. Sáu khí hậu đều đạt giới hạn hồi quy 1%, tăng nhiều nhất ở Denver (+0,651%). Thử nghiệm kết thúc trước bước đóng gói.
