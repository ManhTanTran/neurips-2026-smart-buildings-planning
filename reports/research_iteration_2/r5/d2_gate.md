# R5 — Gate của các thay đổi lệnh HVAC

**Quyết định R5 là giữ Hybrid P5.** Cả ba reset độc lập dừng ở D2. Thiết kế chỉ ghép các reset đã qua sàng lọc, nên R5.4 đóng theo nhánh STOP.

Đã xác minh checksum của kết quả và telemetry của 32/32 lượt. Bốn controller chạy cùng 8 cặp, mỗi lượt 8.640 bước. Tổng thời gian cộng riêng từng lượt là 22,56 giờ. R5 dùng 24 trong ngân sách 128 lượt ứng viên và 8 lượt đối chứng.

| Controller | Điểm trung bình | Chênh lệch vs P5 | P90 theo ca | Ca xấu nhất | Số lần đổi lệnh |
|---|---:|---:|---:|---:|---:|
| Hybrid P5 | 0,052025 | | 0,070637 | 0,077234 | |
| Reset nhiệt độ gió cấp | 0,052025 | 0,000% | 0,070637 | 0,077234 | 0 |
| Reset áp suất gió | 0,052025 | 0,000% | 0,070637 | 0,077234 | 0 |
| Reset nhiệt độ nước nóng | 0,052013 | −0,023% | 0,070637 | 0,077234 | 880 |

- **R5.1** và **R5.2** có cùng điểm với đối chứng trên từng ca. Telemetry ghi nhận 0 lần đổi lệnh ở cả hai biến thể, vì vậy cả hai trượt gate về tác động của reset và mức giảm điểm.
- **R5.3** có lệnh nước nóng thay đổi. Trên bốn ca Minneapolis thuộc nhóm lạnh đã khóa, điểm trung bình giảm từ 0,044821 xuống 0,044798, khoảng 0,053%. P90 khởi động giữ ở 0,187929. Cả điểm tổng lẫn điểm nhóm lạnh đều giảm dưới ngưỡng 5%.
- **R5.4** kết thúc khi cả ba thành phần trượt gate. Ngân sách chạy sâu D3/D4 của R5 được giữ lại.

[Quyết định và gate từng biến thể](decision.json) · Manifest D2 (ngoài kho, `experiments/research-iteration-2/r5/d2/manifest.json`) · Kết quả D2 (ngoài kho, `experiments/research-iteration-2/r5/d2/results.json`)
