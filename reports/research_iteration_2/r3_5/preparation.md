# R3.5 — Chuẩn bị phân bổ lại damper

Bản thử nghiệm phân bổ lại command trong một AHU bằng hai tín hiệu: thiếu hụt nhiệt độ trong mode hiện tại và proxy công suất thiết kế của VAV. Giữ phần command gốc tới 15% độ mở, rồi phân bổ phần còn lại theo nhu cầu. Tổng tích công suất proxy × độ mở giữ nguyên. Nếu thiếu proxy hợp lệ hoặc không thể phân bổ trong giới hạn actuator thì dùng command gốc. SAT, áp suất, HWS và lệnh reheat giữ nguyên.

Con số 15% là phần command dự trữ, không suy ra mức lưu lượng thực. Log cần ghi tỷ lệ fallback và số bước có thay đổi để biết biến thể có thực sự hoạt động trong các kịch bản.

Bảy test đạt cho mức giữ lại, budget, clipping, một và nhiều zone, nhu cầu bằng 0 và proxy thiếu. Test qua policy còn đối chiếu hai vector action của P5 khi proxy thiếu và reset bộ đếm. Chưa có kết quả sàng lọc D2.

[Mã thử nghiệm](../../../research/controllers/adaptive_damper_hybrid.py)

## Khi R2.6 chọn controller họ PID Water

Biến thể PID đọc chế độ sưởi/lạnh từ lỗi AHU của controller nền và chỉ phân bổ trong AHU đang chạy. Nó dùng ngưỡng nhiệt vùng của controller nền, đổi riêng các slot damper, giữ tổng công suất proxy nhân độ mở, và giữ phần command tới 15%. Nếu thiếu setpoint hoặc không khả thi trong giới hạn actuator, biến thể giữ nguyên command của AHU đó và tăng counter fallback.

Bộ 21 kiểm thử đạt. Ca kiểm tra PID có trọng số khác nhau xác nhận damper của zone cần lạnh được mở thêm, damper của zone đối hướng giữ phần dự trữ, tổng có trọng số giữ nguyên và reheat, SAT, áp suất, HWS giữ nguyên. Ca thiếu setpoint xác nhận fallback. Kết quả là kiểm thử hành vi và giới hạn action, chưa có benchmark D2.

## Quyết định D2 với Hybrid P5

**STOP.** Trên đủ tám cặp D2, điểm trung bình `0.05180` giảm 0,42% so với Hybrid P5 (`0.05202`). P90 và ca xấu nhất đạt tiêu chí. Mức giảm trung bình dưới ngưỡng 5%. [Bảng tiến độ D2](../r3_gate/progress.md)
