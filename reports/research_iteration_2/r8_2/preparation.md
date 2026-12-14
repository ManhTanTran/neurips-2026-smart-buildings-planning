# R8.2 — Chuẩn bị đánh giá D5

`research/controllers/run_iteration2_final.py` đọc baseline đã khóa từ R2.6, kiểm tra chuỗi quyết định R3–R5 và biên bản R7, rồi khóa danh tính ứng viên cùng hash bộ D5 trước khi gọi simulator. Nếu cả policy cấu trúc và PPO đủ điều kiện, bước chọn chỉ dùng các ca D4 ghép cặp nhằm tránh chọn theo điểm D5.

D5 dùng cùng 30 ca cho từng policy, 8.640 bước mỗi ca. Chạy tối đa hai policy và 60 episode đầy đủ. Runner lưu điểm từng ca, thành phần reward, thời gian chạy, mean, median, P90 và worst-case. Chênh lệch điểm ghép cặp đi kèm khoảng bootstrap 95% theo cụm tòa nhà. Gate dùng mean, P90 và worst-case. Nếu ứng viên không qua gate, kết quả chọn incumbent.

Kiểm tra cục bộ ngày 2026-12-02: 4 test đạt, bao gồm đối chiếu D4 ghép cặp và quyết định giữ incumbent ở D5. Trạng thái R8.2: đã chuẩn bị runner, đang chờ khóa policy. Chưa chạy episode D5.

## Chạy nối tiếp

Đã đặt tiến trình chờ R7 có quyết định PASS hoặc STOP. Sau đó runner xác minh chuỗi R3–R5, các hash của dữ liệu chấm đã khóa, danh tính controller nền và gate R7. Nếu không có ứng viên qua D4, chỉ chấm incumbent trên 30 ca D5. Nếu có, chấm ghép cặp đủ 60 lượt. Kết luận và bảng điểm được sao lưu vào thư mục này sau khi chạy. Chưa mở D5 hay khóa ứng viên. Bộ 13 kiểm thử gate và điều phối đạt.
