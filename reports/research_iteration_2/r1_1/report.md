# R1.1 — Kiểm kê trace của bảy ca ưu tiên

**Kết quả: PASS.** Xác định được độ phủ của 21 tổ hợp kịch bản/controller. Có 15 trace đủ 8.640 bước, 4 điểm tổng hợp và 2 tổ hợp thiếu cả điểm lẫn trace.

| Nhóm | Trace từng bước | Giới hạn |
|---|---|---|
| 3 ca Phoenix trên seed 501/502/504 | P5, P4, PID Water | Đủ đối chứng cho phân tích theo cặp |
| Minneapolis, building_train_7 | P5, P4, PID Water | Đủ đối chứng cho phân tích theo cặp |
| 2 ca Fairbanks | P5 | P4 và PID Water có điểm tổng hợp |
| Minneapolis, seed 500 | P5 | Chưa có kết quả P4/PID Water |

Trace có nhiệt độ zone, occupancy tổng, reward components và một số tín hiệu AHU. Các cột được liệt kê theo lượt trong inventory. Dữ liệu hiện có chưa đủ để khôi phục mọi setpoint theo zone, command VAV/reheat hay áp suất HWS. Chỉ phân tích chỉ số có phép đo hoặc có thể truy lại nguồn hợp lệ.

Đã đối chiếu tổng reward của trace với summary và điểm M4 với bảng scorer. Hai test đạt. Số lượt mô phỏng mới là 0.

[Inventory, điểm, cột dữ liệu và SHA-256](coverage.json)
