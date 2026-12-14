# Kế hoạch v6 Rule: xử lý dữ liệu → thử rule → ML

**Câu hỏi:** vào một buổi v6 đã chọn làm mát trước giờ, dừng preflush sớm có giảm tổng điểm qua hồi phục mà vẫn giữ tiện nghi không? Đối chứng là v6 Rule Version 2 (#59612289, Kaggle 0.00941). Dữ liệu bật/tắt cũ giúp chọn thiết kế; nhãn cần thu là **chạy ngắn so với chạy đủ theo v6**. [Báo cáo bật/tắt](../../reports/energy/world_model_preflush.md)

| Chat | Công việc | Sản phẩm |
|---|---|---|
| 1 · Dữ liệu | Kiểm tra trace rồi chạy cặp ngắn/đủ nếu replay xác nhận cơ hội | Manifest, trace có checksum, bảng một dòng/buổi, nhãn điểm và tiện nghi |
| 2 · Rule | Dùng lại các cặp để so luôn chạy đủ với áp dụng một trần cố định | Lợi ích qua hồi phục, độ bất định theo tòa, quyết định giữ rule, dừng hoặc mở ML |
| 3 · ML | Chỉ mở khi có đủ buổi độc lập, có cả lợi lẫn hại đáng kể và nhiều tòa | Mô hình chọn ngắn/đủ từ quan sát tại lúc quyết định; kiểm định với cả hai đối chứng |

### Chat 1 · Kiểm tra cơ hội và tạo nhãn

> Dùng đúng quỹ đạo v6 thực, kiểm parity với notebook. Thống kê theo buổi và AHU thời gian quạt chạy dưới tải do preflush, điện phần đuôi và khả năng đổi lệnh cuối. Thử một trần bằng 75% ngân sách danh định nếu có thể biết ngân sách từ lịch/cấu hình trước quyết định; nếu không, khóa một trần số bước cố định trên train. Quy định cách làm tròn, đếm và reset. Không dùng thời lượng thực cuối buổi làm đầu vào. Nếu không cắt được lệnh quạt thực trên ít nhất hai tòa train, báo lý do rồi dừng.
>
> Nếu đạt, chạy ngay các cặp train mới. Khóa danh sách ca/seed trước kết quả, tòa dành riêng cho xác nhận, trần duy nhất, điều kiện tiện nghi và hồi phục cùng hạn chạy. Cùng trạng thái simulator, bộ nhớ và lịch sử cho tới lần rẽ nhánh; giữ lần bật đầu, chốt và policy sau preflush. Mỗi buổi chạy hai nhánh: đủ theo v6 và ngắn theo trần. Ghi đặc trưng công khai tại thời điểm được phép chọn, lệnh thực từng AHU, tổng điểm, điện quạt/lạnh, gas, carbon và tiện nghi. Nhãn Δ = điểm tích lũy ngắn − đủ trên cùng cửa sổ tới hồi phục chung; âm là ngắn có lợi. Báo riêng vi phạm tiện nghi, cặp chưa hồi phục, gần hòa, trùng và không đổi lệnh. Một buổi là một mẫu dù có nhiều AHU. Giao schema, manifest, checksum, bảng cặp, lệnh tái lập và phiếu trên GitHub. Giữ nhãn tòa xác nhận kín đến khi rule/mô hình được khóa.

### Chat 2 · Quyết định bằng rule

> Dùng bảng cặp đã khóa để chấm hai chính sách: luôn theo v6 và áp dụng trần cố định. Báo mức giảm tổng điểm, phân bố dấu và độ lớn Δ, tiện nghi, điện quạt và năng lượng hồi phục theo tòa. Ước lượng trần lợi ích nếu luôn chọn đúng trên train. Nếu trần cố định ổn định và đạt tiện nghi, ưu tiên rule; nếu ngắn thường xấu và dư địa chọn đúng nhỏ, dừng. Nếu có cả hai dấu đáng kể, kiểm tra số buổi độc lập, số tòa và độ phủ đầu vào trước khi mở ML. Tránh đánh giá lặp trên tòa xác nhận: nếu sẽ thử ML, khóa cả rule và ML trước khi mở tập này.

### Chat 3 · Học chọn hành động có giám sát

> Dự báo Δ điểm giữa ngắn/đủ và kiểm tra rủi ro tiện nghi từ dữ liệu có trước quyết định. Bắt đầu bằng mô hình nhỏ, tách theo tòa và chọn ngưỡng trên train. Đánh giá chính sách bằng điểm của hành động nó chọn trong mỗi cặp; báo chênh với v6 gốc và rule cố định, tiện nghi và khoảng bất định theo tòa. Nếu policy thay đổi quyết định nhiều lần trong một buổi, cần pilot vòng kín để kiểm tra quỹ đạo mới. Chỉ đề xuất đóng gói sau xác nhận trên tòa giữ lại.

Các chat dùng simulator công khai, tránh seed 17321 và D5, lưu kết quả có thể chạy tiếp, cập nhật sổ thử nghiệm bằng tiếng Việt. p05/p10 đã được xem chỉ dùng chẩn đoán. Chat nhiệt độ gió cấp tiếp tục độc lập. [Sổ thử nghiệm](../experiments/README.md)
