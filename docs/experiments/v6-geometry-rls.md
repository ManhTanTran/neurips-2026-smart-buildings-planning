# Bộ quan sát RLS và Geometry Prior theo phòng

**Giả thuyết và đối chứng.** Bộ quan sát thích nghi có thể đổi lệnh dưới tải trên nền v6 Rule Version 2 (**#59612289**, **0.00941**). B thêm RLS mặc định. C thêm prior hình học theo phòng vào B. C−B đo phần đóng góp của hình học.

| Ngày | Ứng viên và phép thử | Kết quả |
|---|---|---|
| 10/12/2026 | B−A · pilot 3 ca, 1.152 bước/ca đến hết hồi phục | Điểm đã bù +0,303%. Phạt tiện nghi có người ở Denver tăng +8,153e-06 điểm/bước. |
| 10/12/2026 | C−A · cùng ba ca và cùng seed | Điểm đã bù +0,165%. Phạt tiện nghi có người ở Denver tăng +1,169e-05 điểm/bước. |
| 10/12/2026 | C−B · tác động riêng của prior | Điểm đã bù -0,138%. Phạt tiện nghi có người ở Denver đổi +3,537e-06 điểm/bước. |

**Dừng cả B và C ở pilot.** Cả hai tăng điểm trung bình và vượt dung sai tiện nghi từng ca +1,0e-9 ở Denver. Vòng dev 14 cặp dừng ở cổng pilot. [Báo cáo pilot](../../reports/energy/v6_geometry_rls_pilot.md) · [Số đo và checksum](../../experiments/energy/v6-geometry/results.json)
