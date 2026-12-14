# R6.1 — Kiểm tra dữ liệu mô hình nhiệt

**Kết quả: PASS cho hồi quy ngoại tuyến.** Đã kiểm checksum và provenance của 30 episode P6, gồm 259.200 transition ở mức tòa nhà, với 15 episode P5 và 15 PID Water. Giữ toàn episode trong một nhóm. Hai fold mới dành riêng `building_train_4` hoặc toàn bộ `fairbanks` ở tập kiểm định, tương ứng 5 và 6 episode. Những nhóm này là phần chia lại của dữ liệu công khai P6, không phải D5.

| Fold | Train / kiểm định | Hạng ma trận train | Điều kiện Gram đã chuẩn hóa |
|---|---:|---:|---:|
| Leave building | 25 / 5 | 4/4 | 8,16 |
| Leave weather | 24 / 6 | 4/4 | 2,13 |

Toàn dataset có 1.162.800 dòng zone lấy mẫu. Trong đó 38.712 dòng có nhiệt truyền từ gió cấp theo hướng sưởi, 185.035 theo hướng làm lạnh và 41.198 có proxy reheat dương. Cả train và kiểm định trong từng fold đều có ba trường hợp này. Hạng đầy đủ cho phép thử hệ số bị chặn với dữ liệu hiện có. Nó chưa xác minh quan hệ nhân quả hoặc chất lượng dự báo.

Mô hình dự kiến dùng chênh nhiệt ngoài trời, chênh nhiệt gió cấp có trọng số lưu lượng, và chênh nhiệt nước có trọng số van reheat. Lưu lượng từng zone lấy từ lưu lượng AHU đo được phân bổ theo damper và proxy công suất VAV; đây không phải phép đo lưu lượng ở zone. Feature chỉ đọc quan sát và command tại bước t. Tại R6.2, replay forcing/command từ log chỉ là phép đo dự báo ngoại tuyến và được ghi rõ. R6.3 vẫn cần gate dự báo rồi mới kiểm tra điều khiển vòng kín.

Ba test đạt cho giới hạn action, chia nhóm và xác nhận việc thay dữ liệu tại t+1 không đổi feature t. Không cần thu thêm episode để bắt đầu fit. Kết quả âm MPC của P6/P7 vẫn giữ nguyên.

- [Cấu hình và bounds hệ số](../../../configs/research_iteration_2/r6-dynamics-v1.yaml)
- [Inventory dữ liệu và fold đã khóa](dataset_audit.json)
