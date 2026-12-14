# R2.4 — Đối chiếu PI có setback ngoài giờ

Benchmark dùng đúng 30 cặp public của R2.3 và 8.640 bước mỗi ca. Báo cáo theo cặp sẽ đối chiếu điểm với PI thuần, PID Water và P5. Báo cáo kiểm checksum của log hành động, ghi số bước theo từng lý do và tỷ lệ bước kích hoạt setback. Startup dùng P90 tổn thất lúc khởi động trên cùng cặp; gate R2.5 loại setback khi P90 tăng quá 10% so với PI thuần.

Phép tổng hợp telemetry đã qua thử nghiệm trên hai lượt smoke, có đủ 24 nhãn lý do cho 24 bước. Cả 10 kiểm thử liên quan đạt. Hai lượt smoke chỉ kiểm đường ghi/đọc và checksum, chưa đánh giá reward của R2.4.
