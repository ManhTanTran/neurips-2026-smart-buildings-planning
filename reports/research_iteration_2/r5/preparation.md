# R5 — Chuẩn bị reset riêng từng nhóm thiết bị

| Task | Thay đổi thử nghiệm | Guard và đối chứng |
|---|---|---|
| R5.1 | Làm ấm lệnh SAT khi AHU đang làm lạnh và còn dư địa. | Tăng tối đa 2 K, giảm dần theo thiếu lạnh lớn nhất và khi khí ngoài nóng. Kẹp trong bounds, giữ giới hạn theo band sưởi và nhiệt độ hồi ước lượng từ zone. |
| R5.2 | Giảm lệnh áp suất tĩnh khi damper còn dư địa. | Giữ recirculation gốc, chặn giảm khi damper ≥90% hoặc khí ngoài nóng hơn proxy hồi quá 2 K. Giảm tối đa 15% phần áp suất trên min. |
| R5.3 | Tăng setpoint nhiệt độ nước nóng khi HWS đang bật, van đã mở lớn và vẫn thiếu nhiệt. | Dùng P90 thiếu nhiệt trong các zone có van ≥75%. Boost tối đa 3 K, giữ nguyên áp suất bơm và trạng thái HWS. |
| R5.4 | Tổ hợp duy nhất từ các thành phần đạt sàng lọc. | Chỉ ghép khi có ít nhất hai thành phần đạt. Đo hiệu ứng tương tác trên cùng tập cặp bằng chênh lệch joint trừ tổng chênh lệch từng ablation. |

Năm test đạt cho giới hạn native, guard theo nhiệt ngoài, damper và valve, cách ly action áp suất gió hoặc nhiệt độ nước, và cách ghép ablation. Mã đếm số lần từng reset thay đổi command. Proxy nhiệt độ hồi dùng trung bình nhiệt độ các zone cùng AHU. Command đổi chưa đảm bảo nhiệt độ cấp hoặc lưu lượng thật đổi theo, nên benchmark sẽ đối chiếu telemetry và reward components.

Các thay đổi đang ở dạng mixin cho họ Hybrid. Chưa chạy D2, chờ cấu hình nền sau R4.

[Mã thử nghiệm](../../../research/controllers/reset_hvac_actions.py)

## R5.1 cho họ PID Water

Đã nối reset SAT vào họ PID Water và các recipe PID dùng cho R3/R4. Dùng cùng đường cong R5.1 của Hybrid trong đơn vị native. Chỉ xét AHU đang chạy và có nhu cầu làm lạnh, rồi giữ các lệnh ngoài SAT. Code xử lý tên cảm biến ngoài trời có tiền tố `ahs_`; kiểm thử trên metadata fixture đã bắt được trường hợp ánh xạ này và xác nhận sau khi sửa. Bộ 29 kiểm thử đạt.

Replay 17.280 bước từ hai trace PID Water thật trên 30 và 85 zone đạt kiểm tra shape, bounds, lệnh rời rạc và các slot ngoài SAT. Quy tắc **không đổi SAT ở bước nào** trên hai trace này. Vì vậy chưa có bằng chứng về tác động SAT ở các điều kiện đã replay. Cần dùng nhóm D2 đã khóa và telemetry số bước áp dụng để quyết định có dừng biến thể hay không. [Kết quả replay](pid_sat_offline_replay.json)

## R5.2 và R5.3 cho họ PID Water

Hai biến thể giữ chung các đường cong reset của Hybrid và chuyển đổi theo bounds từng actuator trong metadata. Reset áp suất chỉ giảm lệnh khi damper còn dư địa và điều kiện khí ngoài cho phép, giữ nguyên recirculation. Reset HWS chỉ nâng nhiệt độ nước khi hệ nước nóng đang bật, van mở ít nhất 75% và zone còn thiếu nhiệt. Lệnh áp suất bơm giữ nguyên. Bộ 35 kiểm thử đạt, gồm các ca guard và kiểm tra từng biến thể giữ nguyên các slot ngoài mục tiêu.

Replay hai trace PID Water (30 và 85 zone) xác nhận lệnh hợp lệ và cô lập trên cả 17.280 bước cho mỗi biến thể. Reset áp suất không đổi lệnh trong hai trace. Reset nhiệt độ nước nóng thay đổi 918/8.640 bước ở Atlanta 1 và 6.244/8.640 bước ở Fairbanks 2, với mức tăng tối đa xấp xỉ 3 K theo bounds runtime. Đây là mức thay đổi command trên cùng observation đã ghi, chưa đo tác động lên reward hoặc nhiệt độ thực tế. [Kết quả replay](pid_pressure_hws_offline_replay.json)

## R5.4 — Runner ghép reset và gate nhóm lạnh

R5 có thể dùng incumbent Hybrid hoặc PID kết thúc R4. Mỗi reset chạy riêng trên cùng cặp với incumbent. Runner kiểm số lần công thức thực sự đổi lệnh. Thành phần nước nóng còn cần đạt gate trên nhóm lạnh và P90 startup tối đa tăng 10%. Chỉ ghép khi ít nhất hai thành phần qua mọi kiểm tra D2 của chúng. Runner dùng cùng ca D2 để tính hiệu ứng tương tác và tối đa hai suất D3/D4. Tổ hợp có HWS cũng phải qua gate riêng cho nước nóng.

Mình chọn trước nhóm lạnh bằng cách xếp hạng dải thời tiết theo tổng độ-giờ dưới 18 °C trong 8.640 bước, đọc bằng bộ nội suy của starter kit. Nhóm dùng dải có tổng cao nhất trong từng split: Minneapolis 4 ở D2 (4 cặp), Denver 1 ở D3 (10 cặp) và Fairbanks 6 ở D4 (6 cặp). Gate điểm nhóm lạnh dùng cùng ngưỡng mean/P90/worst với nhóm đầy đủ. Danh sách cặp và SHA của file thời tiết, mã đọc và receipt được lưu trong manifest. [Nhóm lạnh đã khóa](cold_cohorts.json)

Bộ 44 kiểm thử đạt. Test runner xác nhận một HWS có điểm tổng tốt vẫn bị loại khỏi tổ hợp nếu P90 startup xấu. Tiền kiểm xác nhận đủ 8 cặp D2 cho ba reset riêng và cho recipe tổ hợp trên nhánh PID. Chưa chạy benchmark D2 hoặc chốt tổ hợp từ điểm simulator.
