# R4 — Chuẩn bị ba thay đổi theo lịch và xu hướng nhiệt

| Task | Cơ chế thử nghiệm cho họ Hybrid | Kiểm tra đã đạt |
|---|---|---|
| R4.1 | Dùng comfort band trong metadata sớm khi cờ hiện tại tắt và cờ 60 phút tới bật. Nếu thiếu cờ hoặc band, giữ mục tiêu hiện tại. | 8 test về cờ lịch, band thiếu, preheat/precool và reset. |
| R4.2 | Setback theo hai cờ lịch khi mọi zone nằm trong band eco nới 0,25 K. Khi có tín hiệu sắp vào comfort hoặc zone ra khỏi band, trả quyền điều khiển cho policy nền. | 2 test về guard khi nhiệt độ giảm, khởi động, band thiếu và telemetry. Occupancy thiếu chỉ dùng chẩn đoán, không suy ra phòng trống. |
| R4.3 | Dự báo 15 phút từ slope đã lọc riêng theo zone, trong comfort hoặc khi sắp tới comfort. Bỏ bước nhảy >1 K, bỏ nhiễu dưới 0,02 K và kẹp phần bù dự báo trong 0,5 K. | 2 test về nhiễu, outlier, độc lập giữa zone và reset. |

Các thay đổi đọc observation và metadata ở runtime. Lịch địa phương và ngày nghỉ do simulator phản ánh qua cờ comfort. Code theo dõi số bước dùng rule và lý do để đối chiếu với startup loss, comfort, năng lượng và carbon sau benchmark.

Đây là triển khai chuẩn bị cho họ Hybrid. Cấu hình thí nghiệm cuối dựa trên incumbent sau R3. Chưa chấm điểm D2 và chưa chọn biến thể R4.

## R4.1 cho họ PID Water

Biến thể dùng comfort band sớm đúng lúc `comfort_mode_now=0` và `comfort_mode_soon=1`. Lịch của simulator dùng mốc 60 phút tới. Khi cờ hoặc band thiếu, code giữ điều khiển nền. Hai họ controller ghi số bước và lý do áp dụng rule. Biến thể PID đưa band vào cả lớp điều khiển nền và ablation R3 đang bọc bên dưới, rồi khôi phục band eco sau khi tính action.

Hai trace P6 đã kiểm checksum trên topology 30 và 85 zone đều có 264/8.640 bước với cặp cờ `(0, 1)`, tổng 528 cửa sổ kích hoạt theo bước. Các test xác minh preheat, precool, trường thiếu, tắt rule ngoài cửa sổ và khôi phục band. Bộ 25 kiểm thử liên quan đạt. Chưa chạy chấm điểm D2.

## R4.2 cho họ PID Water và gate startup

Biến thể PID dùng cùng cơ chế setback của Hybrid. Nó chỉ tắt AHU và HWS khi hai cờ comfort đều tắt và có nhiệt độ của tất cả zone nằm trong dải eco nới 0,25 K. Khi nhiệt độ vượt dải hoặc cờ sắp tới comfort bật, policy nền điều khiển lại. Occupancy chỉ dùng đếm mức độ thiếu dữ liệu.

Runner R4 tính startup loss từ trace đã xác minh ở D2, D3 và D4. Task R4.2 dùng ngưỡng P90 startup tối đa tăng 10% so với incumbent, kế thừa ngưỡng setback R2.4. Nếu không có cặp startup ghép được, gate không đạt. Chỉ biến thể setback chịu gate này. Bộ 35 kiểm thử đạt, gồm hai ca điểm tổng tốt nhưng bị loại vì startup xấu ở D2 hoặc D4. Chưa có kết quả benchmark R4.

## R4.3 và tiền kiểm runner R4

Đã thêm bản bounded-trend cho họ PID Water. Nó lấy slope từ nhiệt độ đã quan sát của từng zone, dự báo 15 phút và chỉ đưa dự báo vào điều khiển khi có cờ comfort hiện tại hoặc sắp tới. Nếu dự báo tăng độ lớn sai lệch về cùng phía hoặc báo sắp vượt band, controller dựa vào giá trị dự báo. Observation gốc không bị sửa. Lịch sử slope được xóa ở đầu episode.

R4 nhận incumbent Hybrid hoặc PID sau R3. Nếu incumbent đã có cùng quy tắc setback R2.4 với biên 0,25 K, runner ghi STOP cho bản lặp trước D2. Hai biến thể R4 còn lại vẫn sàng lọc. Tiền kiểm manifest trên tám ca D2 đạt cho cả ba gốc PID có ablation R3 phía dưới. Bộ 29 kiểm thử logic, giới hạn action và runner đạt. Chưa chấm R4. Gate riêng để định lượng chatter của R4.3 còn cần kiểm tra trên trace thực nghiệm.

## Gate bật/tắt liên tiếp R4.3

Quy ước trước benchmark: một lần đảo nhanh là đổi lệnh bật/tắt của cùng AHU trong tối đa ba bước (15 phút) kể từ lần đổi trước. Đếm riêng từng AHU và không tính công tắc nước nóng. Chuẩn hóa số lần đảo trên 1.000 AHU-bước để so topology, rồi yêu cầu P90 của ứng viên không vượt P90 incumbent trên các cặp D2, D3 và D4. Đây là chỉ số từ lệnh điều khiển, không phải số lần phần cứng đóng cắt thực tế.

Hai trace P5 đã kiểm checksum cho 103,32 và 112,73 lần đảo nhanh trên 1.000 AHU-bước. Kết quả bộ đếm online khớp phép đếm độc lập offline. Cả 32 kiểm thử đạt, gồm trường hợp trend cải thiện điểm tổng nhưng bị loại do tăng đảo nhanh ở D4. Chưa chấm trend trên D2. [Tiền kiểm từ trace P6](ahu_cycling_preflight.json)
