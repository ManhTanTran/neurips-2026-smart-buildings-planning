# R3.1–R3.2 — Chuẩn bị điều khiển P và PI tại từng zone

Bản triển khai cho họ Hybrid giữ nguyên cách chọn mode AHU, SAT, áp suất và HWS. Riêng damper và reheat nhận effort theo lỗi nhiệt độ của zone được map ở runtime. Biến thể P dùng tỷ lệ tuyến tính. Biến thể PI có hai trạng thái riêng theo zone cho heating và cooling. Tích phân giữ trong phần công suất actuator còn khả dụng, xóa khi vào deadband, đổi mode hoặc reset episode.

Ba test đạt. Chúng kiểm việc thả bão hòa sau 100 bước, đảo mode, mapping và giới hạn action, giữ nguyên các action cấp AHU/HWS, không reheat zone trong band, và reset trạng thái giữa các lượt. R2.6 đã khóa Hybrid P5 và sàng lọc D2 đang chạy.

### Ca D2 đầu tiên

Trên `building_0700/atlanta_4`, P theo zone và Hybrid P5 có cùng tổng reward `-667.3025445159938` sau 8.640 bước. Checksum của `timeseries.csv`, `reward_components.csv`, `ahu_log.csv` và telemetry đều khớp giữa hai lượt. Hybrid P5 đã dùng cùng công thức tuyến tính cho damper. Ở ca này, reheat nằm ở mức lệnh thấp nhất trên toàn bộ 423.360 mẫu của mỗi controller, nên thay đổi từ reheat nhị phân sang tuyến tính chưa tạo khác biệt. Gate R3.1 vẫn cần kết quả đủ tám ca D2, gồm các ca Minneapolis.

Biến thể PI có anti-windup đạt `0.06044` so với `0.07723` của biến thể P, giảm khoảng 21,7%. Số lần AHU đảo chiều nhanh tăng từ 55 lên 389. Đây là kết quả của một ca và sẽ được đối chiếu với bảy ca còn lại.

### Minneapolis 4 trên cùng tòa nhà

Trên `building_0700/minneapolis_4`, điểm của Hybrid P5, P theo zone và PI có anti-windup lần lượt là `0.05621`, `0.05629` và `0.04172`. PI giảm điểm khoảng 25,8% so với P5. Chỉ số comfort, chi phí năng lượng và carbon đều cải thiện trên ca này. Số lần AHU đảo chiều trong ba bước sau lần đổi trước là 166 với P5, 119 với P và 390 với PI. Kết quả hiện mới bao phủ hai trong tám ca sàng lọc.

### Đối chiếu điểm và tần suất đảo chiều trên tám ca D2

Chia số đảo chiều nhanh cho số AHU nhân số bước rồi nhân 1.000 để so các ca có số AHU khác nhau. Bảng dùng các lượt đủ 8.640 bước và so PI có anti-windup với Hybrid P5.

| Ca | Số AHU | Giảm điểm | Đảo chiều nhanh trên 1.000 bước-AHU của P5 | Đảo chiều nhanh trên 1.000 bước-AHU của PI |
|---|---:|---:|---:|---:|
| `building_0700/atlanta_4` | 5 | 21,75% | 1,27 | 9,00 |
| `building_0700/minneapolis_4` | 5 | 25,78% | 3,84 | 9,03 |
| `building_0601/atlanta_4` | 8 | 25,01% | 6,13 | 26,20 |
| `building_0601/minneapolis_4` | 8 | 28,95% | 11,70 | 21,05 |
| `building_0701/atlanta_4` | 11 | −1,64% | 132,92 | 209,18 |
| `building_0701/minneapolis_4` | 11 | 2,84% | 86,35 | 163,74 |
| `building_0603/atlanta_4` | 12 | 20,89% | 65,30 | 95,58 |
| `building_0603/minneapolis_4` | 12 | 32,01% | 40,31 | 49,76 |

PI giảm điểm ở 7/8 ca. Trên Atlanta 4 của `building_0701`, điểm tăng từ `0.04148` lên `0.04216`. Tần suất đảo chiều nhanh tăng trên cả tám ca. Bộ đếm phản ánh thay đổi lệnh AHU trong simulator.

| Controller | Mean | P90 | Ca xấu nhất |
|---|---:|---:|---:|
| Hybrid P5 | 0,05202 | 0,07064 | 0,07723 |
| P theo zone | 0,05204 | 0,07064 | 0,07723 |
| PI có anti-windup | 0,04121 | 0,05373 | 0,06044 |

Hàm gate D2 đã xác nhận PI đạt ba tiêu chí điểm so với cả Hybrid P5 và P theo zone trên đủ tám cặp. Việc khóa danh sách ứng viên chạy D3/D4 chờ kết quả D2 của các biến thể còn lại.

[Bảng tiến độ D2](../r3_gate/progress.md)

[Mã thử nghiệm](../../../research/controllers/zone_demand_hybrid.py)
