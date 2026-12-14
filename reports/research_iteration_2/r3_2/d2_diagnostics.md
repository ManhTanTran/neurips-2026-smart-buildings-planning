# R3.2 — Chẩn đoán PI sau sàng lọc D2

**GO qua D2.** PI có anti-windup giảm điểm trung bình 20,79% so với Hybrid P5 và 20,82% so với P theo zone trên tám ca đủ 8.640 bước. P90 điểm theo ca giảm từ 0,070637 xuống 0,053725 và điểm ca xấu nhất giảm từ 0,077234 xuống 0,060436 so với cả hai đối chứng. Quyết định thay Hybrid P5 chờ kết quả D3 và D4.

| Chỉ số trung bình trên tám ca | Hybrid P5 | P theo zone | PI có anti-windup |
|---|---:|---:|---:|
| Điểm tổng | 0,052025 | 0,052044 | 0,041208 |
| Thành phần điểm tiện nghi | 0,032692 | 0,032698 | 0,022475 |
| Thành phần điểm chi phí năng lượng | 0,015560 | 0,015566 | 0,015061 |
| Thành phần điểm carbon | 0,003773 | 0,003780 | 0,003672 |
| P90 lệch nhiệt trong ca (K) | 1,199 | 1,199 | 1,025 |
| Lệch nhiệt lớn nhất trong ca (K) | 2,554 | 2,492 | 2,692 |
| Đảo chiều nhanh trên 1.000 bước-AHU | 43,48 | 43,12 | 72,94 |

Thành phần tiện nghi đóng góp 94,45% mức giảm điểm tổng so với Hybrid P5. P90 lệch nhiệt giảm ở sáu ca, còn độ lệch lớn nhất tăng ở năm ca. Số lần đổi lệnh AHU trong ba bước sau lần đổi trước tăng ở cả tám ca. Chỉ số nhiệt tính trên các bước thuộc chế độ comfort có người trong tòa nhà. Điểm theo ca và độ lệch nhiệt ở từng zone là hai thước đo riêng.

Recipe sàng lọc dùng gain tích phân 0,04 trên mỗi K·bước, với bước 5 phút. Mỗi zone giữ hai trạng thái tích phân sưởi và làm mát. Phần tích phân giới hạn bởi mức lệnh actuator còn khả dụng và bằng không khi không còn nhu cầu. Khi đổi mode, trạng thái của mode cũ được xóa. Cả hai trạng thái được xóa khi reset episode. Ba test liên quan đến P/PI đã đạt, gồm hồi phục sau 100 bước bão hòa, đổi mode, cô lập trạng thái theo zone và reset.

[Số liệu từng cặp và checksum](d2_comparison.json) · [Sàng lọc D2](../r3_gate/d2_screening.md) · [Tiến độ D3](../r3_gate/d3_progress.md)
