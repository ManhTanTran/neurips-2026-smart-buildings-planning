# R3 — Kết quả sàng lọc D2

Đã xác minh đủ 72 lượt trên tám ca với 8.640 bước mỗi lượt. Hybrid P5 có điểm trung bình 0,052025, P90 0,070637 và ca xấu nhất 0,077234. Điểm càng thấp càng tốt.

| Ứng viên | Trung bình ↓ | Giảm so với P5 | P90 ↓ | Ca xấu nhất ↓ | Gate D2 |
|---|---:|---:|---:|---:|---|
| P theo zone | 0,052044 | −0,04% | 0,070637 | 0,077234 | STOP |
| PI có anti-windup | 0,041208 | 20,79% | 0,053725 | 0,060436 | GO |
| Phối hợp sưởi/làm mát | 0,051818 | 0,40% | 0,070637 | 0,077234 | STOP |
| Damper thích ứng | 0,051804 | 0,42% | 0,070376 | 0,076994 | STOP |
| Max | 0,049751 | 4,37% | 0,070253 | 0,077015 | STOP |
| P90 | 0,050346 | 3,23% | 0,070210 | 0,076655 | STOP |
| Trung bình nhóm 25% zone cao nhất | 0,050297 | 3,32% | 0,070203 | 0,076775 | STOP |
| Kết hợp mean/P90 | 0,050779 | 2,40% | 0,070185 | 0,076629 | STOP |

PI là ứng viên duy nhất qua ngưỡng cải thiện điểm trung bình 5% và các tiêu chí P90/ca xấu nhất khi so với cả Hybrid P5 và P theo zone. P theo zone tiếp tục chạy với vai trò đối chứng để đo riêng tác động của tích phân. Tần suất AHU đảo chiều nhanh của PI tăng trên cả tám ca D2.

D3 đã bắt đầu với ba controller trên 30 ca. Runner sau đó kiểm định D4 trên 18 ca với cùng danh sách. Quyết định thay Hybrid P5 chờ kết quả hai tập.

- [Điểm đủ từng ca](progress.md)
- Dữ liệu R3 D2 (ngoài kho, `experiments/research-iteration-2/r3/d2/results.json`)
- Manifest đã khóa của D3 (ngoài kho, `experiments/research-iteration-2/r3/d3/manifest.json`)
