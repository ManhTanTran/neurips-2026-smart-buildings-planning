# V4 + trung bình động phần dư nhiệt độ

Điều chỉnh dự báo bằng trung bình hai phần dư gần nhất, giới hạn 0,04 K. Đối chứng là v4, điểm Kaggle 0.00953. Ridge đã dừng ở bước ngoại tuyến vì trung bình động có sai số thấp hơn tại cả hai mép tiện nghi.

| Ngày | Phép thử | Kết quả |
|---|---|---|
| 10/12/2026 | Sàng lọc 5 cặp với v4 | Điểm trung bình giảm 0,013%. Phạt tiện nghi giảm 0,00000034. |

**Đang chờ** 14 cặp dev trên ứng viên đã khóa. Đối chiếu mức giảm với ngưỡng 0,5% cùng các điều kiện về tiện nghi, khí hậu và khoảng bootstrap.
