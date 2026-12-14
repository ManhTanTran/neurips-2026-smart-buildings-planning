# R4 — Gate của các luật theo lịch và xu hướng

**Quyết định R4 là giữ Hybrid P5.** Cả ba ứng viên trượt ngưỡng D2 yêu cầu giảm điểm trung bình ít nhất 5%. R4 đóng sau D2 và chuyển cùng controller nền sang R5.

Đã xác minh checksum dữ liệu, summary, chuỗi điểm, lệnh AHU và telemetry của 32 lượt trên 8 cặp. Mỗi lượt có 8.640 bước. Tổng thời gian cộng riêng từng lượt là 22,96 giờ. R4 dùng 24 trong ngân sách 120 lượt ứng viên, cùng 8 lượt đối chứng Hybrid P5. Điểm thấp hơn là tốt hơn.

| Controller | Điểm trung bình | Chênh lệch vs P5 | P90 theo ca | Ca xấu nhất | Gate D2 |
|---|---:|---:|---:|---:|---|
| Hybrid P5 | 0,052025 | | 0,070637 | 0,077234 | Đối chứng |
| Khởi động theo lịch | 0,051290 | −1,41% | 0,070076 | 0,076676 | STOP |
| Setback ngoài giờ | 0,052026 | +0,0024% | 0,070637 | 0,077234 | STOP |
| Đón trước xu hướng nhiệt độ | 0,051806 | −0,42% | 0,070498 | 0,076966 | STOP |

- **R4.1** kích hoạt khởi động sớm trong 2.112 bước cộng trên 8 ca. P90 điểm phạt khởi động giảm từ 0,18793 xuống 0,18701. Mức cải thiện điểm tổng dưới ngưỡng.
- **R4.2** áp dụng setback trong 2.076 bước. Điều kiện nhiệt độ chặn 38.724 bước ngoài giờ. P90 điểm phạt khởi động giữ ở 0,18793, trong giới hạn cho phép. Điểm tổng trung bình hầu như bằng Hybrid P5.
- **R4.3** dùng xu hướng trong 25.627 bước. P90 số lần đảo chiều nhanh tăng từ 100,32 lên 150,51 trên mỗi 1.000 bước-AHU. Gate yêu cầu P90 này không tăng.

[Quyết định và gate từng ứng viên](decision.json) · Kết quả D2 (ngoài kho, `experiments/research-iteration-2/r4/d2/results.json`) · [Xác minh smoke](smoke_recovery.md)
