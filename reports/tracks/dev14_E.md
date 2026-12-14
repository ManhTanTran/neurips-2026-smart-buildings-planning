# Dev14 · E · Nhiệt độ phòng thấp nhất và thời gian dưới ngưỡng

**Chỉ building_0610/denver_1 (D3) có phòng dưới 8°C.** Cả sáu phương án có cùng 1.591 bước dưới 0°C, tức 132 giờ 35 phút trong 720 giờ của ca này. Không phương án nào giảm thời gian dưới 0°C so với v23c. Hai ca Fairbanks và bốn ca Minneapolis đều có 0 giờ dưới cả ba ngưỡng.

## Kết quả 14 ca

Thời lượng bên dưới là tổng số giờ có ít nhất một phòng dưới ngưỡng trong 14 ca, mỗi phương án có 10.080 giờ quan sát. Toàn bộ thời lượng đến từ Denver. Cột Δ so với v23c dùng phút. Nhiệt độ ghi đến sáu chữ số thập phân để đối chiếu dữ liệu xuất, không biểu thị độ chính xác vật lý.

| Phương án | Tmin °C | Dưới 0°C | Dưới 5°C | Dưới 8°C | Δ phút dưới 5°C | Δ phút dưới 8°C |
|---|---:|---:|---:|---:|---:|---:|
| v23c | −15,245703 | 132h35 | 206h50 | 287h50 | 0 | 0 |
| D1 | −15,245673 | 132h35 | 206h55 | 289h00 | +5 | +70 |
| AM | −15,245734 | 132h35 | 206h55 | 289h00 | +5 | +70 |
| A | −15,245703 | 132h35 | 206h50 | 287h50 | 0 | 0 |
| AD | −15,245673 | 132h35 | 206h55 | 289h00 | +5 | +70 |
| ADB | −15,245673 | 132h35 | 206h55 | 289h00 | +5 | +70 |

Tại Denver, A khớp v23c từng bước về việc có phòng dưới mỗi ngưỡng. D1, AM, AD và ADB đều thêm một bước dưới 5°C. Dưới 8°C, mỗi phương án này thêm 15 bước và tránh được một bước so với v23c, chênh ròng 14 bước. Chênh lệch Tmin giữa sáu phương án tại Denver dưới 0,0001°C.

- Cả sáu chạm Tmin ở bước 8.284 (đếm từ 1), nhãn thời gian thứ Hai 00h15. Có 6 đợt liên tục dưới 0°C, đợt dài nhất 50 giờ 35 phút. Phòng lạnh nhất có thể thay đổi giữa các bước.
- Trong 132 giờ 35 phút dưới 0°C, khung 19–06h chiếm 63 giờ 20 phút và phần còn lại 69 giờ 15 phút. Thứ Bảy và Chủ nhật cộng lại chiếm 118 giờ 50 phút. Hai cách phân nhóm này chồng lấn.
- Ở tất cả các bước dưới 8°C, tổng số người ghi nhận trong tòa bằng 0. Dữ liệu không cho biết danh tính phòng lạnh nhất.

## Fairbanks và Minneapolis

Tmin °C của từng ca. Các cột được làm tròn đến 0,001°C. Ca 0603 ở Minneapolis đến gần ngưỡng 8°C nhất trong nhóm này, còn cách khoảng 0,85°C.

| Ca | v23c | D1 | AM | A | AD | ADB |
|---|---:|---:|---:|---:|---:|---:|
| 0630/fairbanks_6 | 17,781 | 17,781 | 17,782 | 17,778 | 17,779 | 17,778 |
| 0631/fairbanks_6 | 17,492 | 17,492 | 17,491 | 17,492 | 17,492 | 17,492 |
| 0601/minneapolis_4 | 12,167 | 12,167 | 12,167 | 12,167 | 12,167 | 12,167 |
| 0603/minneapolis_4 | 8,850 | 8,850 | 8,850 | 8,850 | 8,850 | 8,850 |
| 0700/minneapolis_4 | 12,423 | 12,423 | 12,423 | 12,423 | 12,423 | 12,423 |
| 0701/minneapolis_4 | 14,216 | 14,216 | 14,216 | 14,216 | 14,216 | 14,216 |

## Phương pháp và giới hạn

Đã đọc 7 ZIP, mỗi ZIP có 12 cặp JSON và NPZ, tổng 84 lượt × 8.640 bước = 725.760 bước, seed 71004. Đối chiếu 14 ca với cases.json và lịch từng notebook, phiên bản gói, độ dài, điểm, Tmin, ba mã băm initial_sha, occupancy_sha, zone_sha, giờ, thứ và số người giữa các nhánh. Phiên bản gói dùng chung là 2d6d80d9475dcaeb17ea7020144df704b9a9c9e1ac8f2ff2a7ab21d5a8496fdc.

Mỗi bước có một giá trị tmin là nhiệt độ thấp nhất trong các phòng từ phản hồi môi trường, đơn vị K trong NPZ. Cực tiểu toàn lượt ở JSON đã đổi sang °C. Với ngưỡng T, đếm các bước có tmin < 273,15 + T, chia 12 để ra giờ. Một bước có nhiều phòng dưới ngưỡng vẫn chỉ đóng góp 5 phút. **Không thể tính giờ·phòng, số phòng hay nhiệt độ từng phòng từ chuỗi này.** Các ngưỡng lồng nhau nên không cộng ba cột thời gian. Kết quả chỉ áp dụng cho các ca và seed đã đo, không xác định quy định của BTC hoặc mức an toàn vật lý.

## Tệp kèm theo

- [Chi tiết 84 lượt](dev14_E_cases.csv) gồm Tmin, bước chạm đáy, thời lượng, chênh lệch, giờ phát sinh và tránh được, đợt dài nhất, giờ đêm và giờ tòa có người, mã băm ZIP.
- [Tổng hợp theo khí hậu và toàn bộ](dev14_E_summary.csv) gồm số ca dưới mỗi ngưỡng và tổng giờ. Các cột hours, delta_h, new_h, avoided_h, longest_h dùng giờ thập phân, hậu tố 0, 5 hoặc 8 chỉ ngưỡng °C.
- [Mã phân tích](../../research/energy/v23c_frost/dev14_E.py) và [kiểm thử giả](../../research/energy/v23c_frost/test_dev14_E.py). Chạy python dev14_E.py để đọc lại các ZIP tại thư mục dev14 đã tải. Không gọi API hoặc mô phỏng.
