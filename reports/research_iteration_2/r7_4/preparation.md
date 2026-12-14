# R7.4 — Chuẩn bị đánh giá pilot trên D3 và D4

Evaluator đọc ba checkpoint đã khóa và đối chứng zero residual. D3 gồm hai kịch bản, bốn policy, tổng tám lượt. D4 gồm ba kịch bản, bốn policy, tổng 12 lượt. Mỗi lượt dùng evaluator chính thức, đủ 8.640 bước, kiểm artifact trước khi lấy điểm, và lưu reward components, runtime cùng provenance.

Giới hạn D3 yêu cầu ít nhất seed tốt nhất giảm mean 5%, cả ba seed cải thiện cùng chiều và có P90/worst trong giới hạn. D4 kiểm đúng seed đã khóa từ D3, với ba seed giữ chiều cải thiện và tail. Không đổi sang seed khác vì điểm D4. D4 chỉ mở sau PASS D3 cùng checksum train.

Hai test gate đạt, gồm trường hợp dừng vì seed ngược chiều hoặc trượt tail và trường hợp D4 có seed khác tốt hơn nhưng giữ lựa chọn từ D3. Chưa có checkpoint đã train hay điểm R7 thực nghiệm.

[Evaluator pilot](../../../research/rl/evaluate_residual.py)

## Nối chuỗi pilot

Đã đặt tiến trình chờ R3–R5 để giữ giới hạn worker. Khi tới lượt, R7 chạy zero residual và kiểm thử actor trước khi huấn luyện đủ ba seed trong trần 100.000 transition D2. Pilot dùng R2.6 làm nền và mở đúng hai cặp D3. Nếu D3 STOP thì không mở D4. Nếu D3 PASS, chấm ba cặp D4 cho controller nền và cả ba seed, giữ seed được chọn trước ở D3. Không tăng ngân sách huấn luyện.

Kết luận cuối được lưu ở `r7_4/final_gate.json`, kèm checksum mô hình và nguồn trong manifest khi có training. Cả 18 kiểm thử R7 đạt, gồm kiểm dừng tại zero residual, D3 và D4. Hiện chưa có chạy R7 thật.
