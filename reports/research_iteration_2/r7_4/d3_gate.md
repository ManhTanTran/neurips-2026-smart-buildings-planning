# R7 — Kết quả pilot PPO và quyết định

**STOP tại D3.** Seed tốt nhất giảm điểm 0,66% so với Hybrid P5. Gate yêu cầu mức giảm ít nhất 5% và tính nhất quán giữa ba seed. Seed 47 làm điểm tăng 1,08%. R7 dừng trước D4 và giữ Hybrid P5.

| Controller | Điểm trung bình | Chênh lệch vs P5 | P90 theo ca | Ca xấu nhất |
|---|---:|---:|---:|---:|
| Hybrid P5 với residual bằng 0 | 0,039172 | | 0,051839 | 0,055005 |
| PPO seed 11 | 0,038976 | −0,50% | 0,051516 | 0,054651 |
| PPO seed 23 | 0,038913 | −0,66% | 0,051543 | 0,054701 |
| PPO seed 47 | 0,039596 | +1,08% | 0,052520 | 0,055751 |

R7.1 xác minh action và reward khớp từng bước khi residual bằng 0 trên hai topology. R7.2 kiểm thử actor dùng chung trọng số với residual giới hạn ±0,10. Pilot dùng đúng 100.000 transition D2, chia thành 33.334, 33.333 và 33.333 cho mỗi seed, tổng thời gian huấn luyện 7,26 giờ. Đã xác minh số bước và SHA-256 của ba checkpoint cuối.

D3 chấm bốn controller trên `building_0721/denver_1` và `building_0615/phoenix_7`. Đã xác minh 8/8 lượt đều có 8.640 bước cùng đủ checksum kết quả. P90 và ca xấu nhất mô tả hai ca đã khóa. Điểm thành phần từng ca nằm trong biên nhận.

[Kiểm định residual bằng 0](../r7_1/results.json) · [Kết quả D3](../r7_3/d3_results.json) · [Quyết định](final_gate.json)
