# R3.1 — Điều khiển P theo zone

**STOP tại D2.** Điểm trung bình tăng từ 0,052025 với Hybrid P5 lên 0,052044 với P theo zone, tương đương xấu hơn 0,037%. Ngưỡng để đi tiếp là giảm ít nhất 5%. P90 của điểm theo ca giữ ở 0,070637 và điểm ca xấu nhất giữ ở 0,077234. P theo zone tiếp tục làm đối chứng của R3.2 để đo tác động của tích phân.

Tám cặp đều đủ 8.640 bước. Trên bốn ca Atlanta, điểm, độ lệch nhiệt độ và số lần AHU đảo chiều nhanh trùng nhau. Trên bốn ca Minneapolis, điểm tăng nhẹ dù số lần đảo chiều nhanh giảm ở từng ca.

| Tòa nhà, Minneapolis 4 | P90 lệch nhiệt P5 → P (K) | Lệch nhiệt lớn nhất P5 → P (K) | Lệnh AHU đảo chiều nhanh P5 → P |
|---|---:|---:|---:|
| `building_0700` | 1,2601 → 1,2594 | 2,5484 → 2,5424 | 166 → 119 |
| `building_0601` | 1,3500 → 1,3501 | 2,1082 → 2,1082 | 809 → 775 |
| `building_0701` | 0,9187 → 0,9183 | 2,4393 → 2,3211 | 8.207 → 8.165 |
| `building_0603` | 1,0033 → 1,0029 | 4,5493 → 4,1771 | 4.179 → 4.091 |

Độ lệch nhiệt là khoảng cách ngoài dải setpoint, tính trên tất cả zone tại các bước có người trong tòa nhà và ở chế độ comfort. Bộ đếm AHU ghi lần đổi lệnh trong ba bước sau lần đổi trước.

### Kiểm định hành động

Đã chạy lại ba test của P và PI. Hai lượt smoke trên topology 30 và 85 zone đều hoàn tất 12 bước. Log lý do hành động ghi bốn observation kiểm thử với recipe đã khóa, bao phủ sưởi, làm mát, nghỉ và giới hạn actuator. Trên cùng observation, các action AHU và nước nóng khớp Hybrid P5. Với nhu cầu sưởi 1 K, P phát damper và reheat ở 50% dải lệnh. Với nhu cầu 5 K, hai lệnh chạm trần. Khi làm mát, reheat ở mức thấp nhất.

Trên ca `building_0700/atlanta_4`, cả hai controller giữ reheat ở mức thấp nhất trên 423.360 mẫu. Với cùng tòa nhà ở Minneapolis, Hybrid P5 dùng hai biên, còn P phát 3.119 lệnh nằm giữa hai biên. Kết luận về cơ chế ghép từ log lý do trên observation kiểm thử và telemetry tổng hợp của các lượt D2.

[Số liệu từng cặp, hash, smoke và log lý do](d2_comparison.json) · [Sàng lọc các ứng viên R3](../r3_gate/d2_screening.md)
