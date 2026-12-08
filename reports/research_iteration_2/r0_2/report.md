# R0.2 — Khóa protocol và nhóm dữ liệu

**Kết quả: PASS cho protocol theo building seed và đoạn thời tiết.**

| Tập | Vai trò | Cặp |
|---|---|---:|
| D0 | Lịch sử public đã dùng để chọn P5 | 30 |
| D1 | Lịch sử M4 theo nhóm | 18 |
| D2 | Sàng lọc | 8 |
| D3 | Chọn baseline và ứng viên, gồm 12 cặp đã chỉ định cho R2 | 30 |
| D4 | Kiểm tra theo nhóm trước khi chọn finalist | 18 |
| D5 | Đánh giá cuối, khóa danh sách trước khi chọn ứng viên | 30 |

Manifest loại các seed 500–504 và các đoạn đã dùng trong lịch sử được kiểm kê. Các đoạn trên cùng file khí tượng cách nhau ít nhất 30 ngày. Sáu trạm starter kit đều đã xuất hiện trong lịch sử. D5 dùng sáu seed mới × năm đoạn chưa dùng thuộc bốn trạm đã biết. Phạm vi kết luận là tòa nhà và đoạn thời tiết chưa thấy. Cần xác minh generator tạo được geometry từ seed đã khóa trước lượt chấm điểm đầu tiên. Nếu seed không hợp lệ, phải lập phiên bản split có provenance trước khi xem điểm.

Inventory có 150 dòng tổng hợp P2, 30 dòng P4, 57 summary M4, 139 summary P5 và 30 bộ transitions P6. Các summary M4/P5 đều có timeseries tương ứng. M4 gồm cả ba lượt smoke. P2/P4 có bảng điểm nhưng inventory hiện tại thiếu trace từng bước.

Sáu test đạt, gồm tái lập manifest và SHA-256, bắt trùng seed/đoạn thời tiết/cặp, sai số cặp và giao thời gian trên cùng file khí tượng. Số lượt mô phỏng R0.2 là 0.

- [Split đã khóa](../../../configs/research_iteration_2/splits-v1.yaml)
- [Checksum](../../../configs/research_iteration_2/splits-v1.sha256)
- [Inventory theo lượt](artifact_inventory.csv)

## Kiểm tra hình học trước R2

Generator chính thức chấp nhận 16/26 seed ban đầu. Mười seed còn lại bị loại vì có zone nhỏ hơn 20 m². Đã dùng seed dự phòng đạt kiểm tra hình học theo thứ tự tăng dần trong từng nhóm, trước khi chấm D2–D5. Giữ nguyên đoạn thời tiết, số cặp và các tập con. Split v1 được giữ để truy lại quyết định.

- [Split v2 dùng cho các lượt mới](../../../configs/research_iteration_2/splits-v2.yaml)
- [Checksum v2](../../../configs/research_iteration_2/splits-v2.sha256)

Generator đã tạo và kiểm checksum của toàn bộ 56 kịch bản dùng trong phát triển và kiểm định nhóm. D5 vẫn chờ giai đoạn final.

- [D2 — 8 kịch bản](scenario_receipt_d2_pairs.json)
- [D3 — 30 kịch bản](scenario_receipt_d3_pairs.json)
- [D4 — 18 kịch bản](scenario_receipt_d4_pairs.json)
