# V3 CMA + làm mát trước giờ và nước nóng theo tải coil

Làm mát trước giờ có thể đổi nhu cầu sưởi coil đầu ca. Pilot ghép cặp bốn nhánh trên tập train để đo điểm sau hồi phục và kiểm tra phần nhiệt còn trong bồn. A là v3 CMA (Kaggle 0.00944). P là quy tắc B của bài #59612289. W là 4C của bài #59613608. PW dùng cả hai.

| Ngày | Phép thử | Kết quả |
|---|---|---|
| 10/12/2026 | Mở pilot A/P/W/PW | Chọn ca theo telemetry của các bản đơn. |
| 10/12/2026 | Khóa hiện vật và tiêu chí | B và C vẫn chờ điểm lúc khóa. Chọn B theo pilot Denver. Đã đối chiếu từng ô của P và W với phiên bản đã nộp. [Manifest](../../experiments/energy/preflush-coil/manifest.json) |
| 10/12/2026 | Khóa Phoenix 8 và Phoenix 4 | Chu kỳ 31/10 của Phoenix 8 có 30 bước lệnh preflush ở P và 25 bước W đổi lệnh dưới tải. Phoenix 4 là đối chứng nóng. Chạy bốn nhánh độc lập với seed người 72001. |

Chỉ nộp PW nếu cả hai cơ chế đổi lệnh trong cùng một chu kỳ, điểm sau hồi phục trung bình giảm so với cả ba đối chứng, tiện nghi nằm trong dung sai và từng ca không lùi quá 1% so với bản đơn tốt nhất. Manifest khóa mốc hồi phục, nhiệt bồn và cách tính điểm.
