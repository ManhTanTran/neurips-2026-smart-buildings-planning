# R2.3–R2.5 — Chuẩn bị baseline và đối chứng

Đã khóa gain PI theo từng zone ở cấu hình v1. Tích phân độc lập theo VAV, xóa khi vào deadband hoặc đảo dấu và giới hạn theo khoảng actuator còn khả dụng. Controller kế thừa logic AHU/HWS của PID Water để đối chiếu thay đổi trong command damper/reheat. Adapter dùng evaluator chính thức và ghi số mẫu, min/max và lần chạm biên cho từng nhóm actuator.

Biến thể ngoài giờ chỉ setback khi hai cờ comfort hiện tại và comfort trong 60 phút tới đều bằng 0 và có nhiệt độ hợp lệ cho các zone đã map. Mọi zone phải nằm trong band eco nới 0,25 K. Nếu thiếu cờ hoặc vượt band, biến thể dùng PI gốc. Adapter ghi số bước theo lý do quyết định.

Đã chạy 10 test đơn vị cho PI, điều kiện setback và thống kê command. Đã tạo và kiểm 12 kịch bản D3 dành cho R2.5, với SHA-256 của config, floor plan và zone map theo split v2. Chưa chạy chấm điểm trên D3.

Runner đã đăng ký cả hai biến thể, ghi telemetry theo attempt và đối chiếu số bước cùng checksum trước khi dùng kết quả. Suite runner + hai policy đạt 13 test. Runner bản mới cũng kiểm lại được bốn artifact smoke từ manifest v1.

**Smoke trên topology thật: PASS 4/4.** Hai policy đều chạy đủ 12 bước trên ca 30 zone/3 AHU và ca 85 zone/9 AHU. Telemetry đủ sáu nhóm actuator. PI có setback ghi 12/12 bước theo nhánh setback trong mỗi ca smoke, do cửa sổ bắt đầu ngoài giờ. Dùng một worker trong lúc lượt PID Water cuối dùng worker còn lại. Lượt chấm D0 (30 cặp) chờ tổng hợp ba trace R2.2 và quyết định PASS.

Đã kiểm script so sánh D0/D3 bằng hai test riêng. Điểm lịch sử được tái lập từ 30 cặp đã khóa. D3 cần đủ bốn controller, có đối chiếu theo cặp và bootstrap theo tòa nhà để mô tả bất định của mẫu nhỏ. Gate PI ngoài giờ dùng P90 loss giờ đầu comfort trên các cặp khớp với PI gốc, ngưỡng tối đa tăng 10%. Dùng quy tắc này trước khi đọc kết quả D3.

Đã xếp hàng R2.4–R2.6 theo kết quả R2.3. Khi đủ 30 kết quả PI hợp lệ, pipeline lưu đối chiếu D0, chạy 30 cặp cho PI có setback, rồi chạy ma trận 48 lượt D3 với hai worker. Kết quả R2.6 chỉ được khóa khi gate trỏ đúng manifest và hash nguồn đã đánh giá. Test khóa baseline đã xác nhận từ chối trường hợp trượt gate hoặc manifest bị đổi.

- [Cấu hình PI](../../../configs/research_iteration_2/reference_zone_pi-v1.yaml)
- [Cấu hình PI có setback](../../../configs/research_iteration_2/zone_pi_offhours-v1.yaml)
- [Artifact kịch bản D3](scenario_receipt_d3_r2_subset.json)
- [Kết quả 4 lượt smoke](pi_smoke_results.json)

Khi đủ 30 cặp, chuỗi R2 tự ghi `benchmark.md` cho R2.3, R2.4 và R2.5. Báo cáo hiển thị mean, median, P90, ca xấu nhất và ba thành phần reward trên cùng nhóm. R2.6 ghi controller đã khóa và liên kết tới các gate D3. Đã thử phần sinh bảng bằng dữ liệu lịch sử 30 cặp và xác nhận tái lập mean P5 0,04311 và PID Water 0,05787. Bộ 10 kiểm thử liên quan đạt.

Tiền kiểm manifest ngày 2026-12-02 xác nhận manifest R2.3 đang chạy vẫn khớp source, kịch bản và cấu hình hiện tại. R2.4 có đúng 30 cặp public giống R2.3. R2.5 có 12 cặp D3 tách khỏi D0 và bốn controller, tổng 48 episode. Hai cấu hình PI trong R2.5 khớp chính xác với cấu hình public tương ứng. Kiểm tra dựng manifest trong bộ nhớ, không chạy thêm episode.
