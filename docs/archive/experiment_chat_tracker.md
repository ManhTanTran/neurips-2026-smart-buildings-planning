# Kế hoạch thử nghiệm HVAC theo chat

Cập nhật lúc 00:08 ngày 10/12/2026, giờ Việt Nam. Mốc Kaggle đã xác nhận là **v3 CMA 0.00944**. V4 đạt **0.00953**. Điểm càng thấp càng tốt. Số phần trăm ở bảng dưới là kết quả cục bộ so với bản nền của từng hàng.

| Chat phụ trách | Ứng viên và đối chứng | Đã xác nhận | Mốc tiếp theo |
|---|---|---|---|
| 1 · Xây dựng nhận biết phòng trống (phiên cũ) | V3 + P4.5 nới 3 K ở phòng được dự đoán trống, đối chứng v3 | Phát lại cùng quan sát thấy đổi lệnh ở 153 bước Phoenix và 174 bước Atlanta. Chat đang chạy lại pilot sau lỗi ghi kết quả. | Chốt điểm vòng kín gồm buổi chiều, qua đêm và hồi phục tới 13h hôm sau. Quyết định nộp theo điều kiện pilot. |
| 2 · Tổ chức phiên bản controller HBD (phiên cũ) | **V4** + trung bình hai phần dư nhiệt độ gần nhất, giới hạn 0,04 K, đối chứng v4 | Qua 5 cặp sàng lọc, điểm giảm 0,013%, phạt tiện nghi giảm 0,00000034. Đã khóa ứng viên và bắt đầu 14 cặp dev. Ridge đã dừng ở bước ngoại tuyến. | Chờ kết quả dev, đối chiếu ngưỡng giảm 0,5% và các điều kiện đã khóa. Bản nền của kết quả này là v4. |
| 3 · Tạo notebook làm mát sớm (phiên cũ) | A = v3, B = v3 + quy tắc dùng gió ngoài trước ca, C = v3 + mô hình R0 chọn thời điểm | Pilot Denver giảm 2,41% với B và 2,13% với C so với A. Kaggle tiếp nhận B **#59612289**, C **#59612270**, cả hai Version 2. | Chờ hai điểm Kaggle, so từng bản với 0.00944 và so C với B để đo phần ML đóng góp. [Báo cáo pilot](../../reports/energy/v6_preflush.md) |

## Hai việc đã có prompt, chưa thấy chat phụ trách trong ba chat trên

- **V3 + nước nóng theo tải coil.** Nếu triển khai, dùng một chat riêng. Kiểm tra lúc bơm chạy xem lệnh nước có đổi nhiệt độ nước thực, gas và tiện nghi trước khi nộp.
- **V3 + trung bình động.** Đây là phép thử chuyển cấu hình sang v3. Dùng kết quả dev của chat 2 để quyết định ưu tiên, sau đó phát lại trace v3 để đếm số lệnh thực sự đổi trước khi cân nhắc một notebook.

## Cách chốt vòng này

Ghi điểm của hai submission đã gửi vào hàng 3. Ghi quyết định pilot hồi phục vào hàng 1 và kết quả đủ 14 cặp dev vào hàng 2. Mỗi kết quả ghi kèm bản cha, tập chấm và submission ID nếu có. Giữ các ứng viên độc lập tới khi biết thay đổi nào vượt mốc của chính nó.
