# R2.1 — Kiểm tra notebook tham khảo

**Kết quả: hoàn tất audit.** Đọc tĩnh 5 notebook lấy từ API Kaggle và lưu version cùng SHA-256. Không chạy cell, tải weights hay đưa source ngoài vào project.

| Nguồn | Xác minh từ nội dung tải về | Kết quả tác giả báo cáo và quyết định |
|---|---|---|
| [Probe ZT Best](https://www.kaggle.com/code/malyshevdanil/smart-buildings-probe-zt-best), v3 | PI từng zone, mapping theo metadata, biến thể giữ thời gian chạy lạnh tối thiểu. | Tác giả ghi nhận giữ chế độ lạnh giúp khí hậu nóng, giữ chung cả sưởi gây bất lợi ở Fairbanks. Tác giả ghi một số ablation SAT, quạt và start thất bại. Dùng làm căn cứ thiết kế baseline PI độc lập. |
| [Residual PPO](https://www.kaggle.com/code/alexchilton/yes-rl-can-run-a-building-residual-ppo), v34 | Notebook nạp code và weights từ dataset riêng. Tài liệu bên trong mô tả nền PI + off-hours, residual bị giới hạn, biến thể dịch mục tiêu zone, pre-start, và điều khiển rời rạc giữ theo nền. Dataset trainer/weights chưa được audit. | Tác giả báo cáo có checkpoint cải thiện và có checkpoint suy giảm mạnh ở Fairbanks. Các lượt lớn dùng nhiều triệu bước và nhiều worker. Bảng có score từ vòng trước và phép đánh giá theo cơ chế tính phí khác. Chỉ dùng làm động lực để kiểm zero residual, seed và tail trong pilot 100k. |
| [CPU A](https://www.kaggle.com/code/danielwuu/cpu-a-alpha075-control-20261022), v1 | Notebook bọc hai mô hình NumPy nhúng, kiểm hash và có guard độ bất đồng, phục vụ inference CPU. | Điểm 0.01062 được tác giả gắn với submission lịch sử, chưa đo lại ở notebook này. Metadata API của bản đã tải ghi Internet bật, trong khi hướng dẫn notebook yêu cầu tắt. Chưa đủ bằng chứng tương thích để dùng làm baseline. |
| [CPU B](https://www.kaggle.com/code/danielwuu/cpu-b-conditional-hotwater-20261022), v1 | Notebook ghi một biến thể reset nhiệt nước dựa trên thiếu nhiệt và trạng thái áp suất, cho biết sử dụng quan sát ở bước hiện tại. Có chung khung ensemble và provenance với CPU A. | Tác giả ghi chưa qua đánh giá vòng kín đầy đủ hoặc Kaggle. Dùng để đặt câu hỏi vật lý cho R5.3, giữ ngưỡng riêng của Iteration 2. |
| [Hot Loop Full Nov14](https://www.kaggle.com/code/penguin069/smart-buildings-hot-loop-full-nov14), v1 | Có controller theo tầng và hàm cập nhật theo trạng thái quan sát. Phần mô tả nói rõ lợi ích chính phụ thuộc vào cách hạch toán simulator cũ. Notebook ghi nguồn CPU A/B cùng các biến thể liên quan. | Loại khỏi tập tái lập theo phạm vi nghiên cứu. Không dùng điểm hoặc kết quả tính phí phiên bản trước làm đối chứng. |

Các điểm trong notebook là số tác giả báo cáo. Các giả thuyết về PI, off-hours, reset theo nhu cầu và residual sẽ được kiểm bằng đối chứng đã khóa tại repo này. Version notebook, dataset và simulator là ba nguồn provenance riêng.

Cả năm phản hồi API thiếu trường license rõ ràng trong metadata. Probe ZT ghi dùng baseline Apache-2.0 của ban tổ chức, và notebook Residual PPO ghi Probe ZT là Apache-2.0. Hai ghi nhận này được lưu làm attribution. Chọn tự viết baseline từ giao diện và baseline chính thức đã ghim, giữ NOTICE, và chỉ dùng các notebook khác như tài liệu tham khảo. Các dependency được trích dẫn nhưng chưa đủ license/source đã xác minh cũng nằm ngoài tập tái lập.

[Phiên bản, cấu hình và hash](reference_inventory.json)
