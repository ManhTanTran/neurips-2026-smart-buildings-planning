# Dev_14 · D1 và AM so với v23c

**Đề xuất giữ D1 làm ứng viên ưu tiên, giữ v23c làm đối chứng và dừng AM ở cấu hình này.** D1 giảm điểm ở 12/14 ca, không vi phạm ngưỡng tiện nghi T6 trên dev và thắng AM ở 11/14 ca. Ưu thế trung bình của D1 so với AM còn chưa chắc chắn khi lấy mẫu lại theo tòa. D1 vẫn có 3 vi phạm lịch sử trên train. Nếu yêu cầu qua cả hai tập với 0 vi phạm, chưa nhánh nào có đủ bằng chứng để thay v23c.

## Kết quả đủ 30 ngày

Điểm càng thấp càng tốt. Trung bình đều 14 ca của abs(mean(reward)) là 0,009040629 với v23c, 0,009034660 với D1 và 0,009036824 với AM. Mọi Δ điểm và thành phần dưới đây đều theo đơn vị 10⁻⁶ điểm, lấy nhánh đầu trừ nhánh sau. Phần trăm tính trên trung bình nhánh sau.

| So sánh | Δ | Δ % | Thắng | Vi phạm T6 | Khoảng 95% theo tòa | Δ bỏ tòa tốt nhất |
|---|---:|---:|---:|---:|---:|---:|
| D1 − v23c | −5,968 | −0,06602% | 12/14 | 0 | [−8,370 đến −3,684] | −4,965 bỏ 0630 |
| AM − v23c | −3,805 | −0,04208% | 10/14 | 1 | [−7,346 đến −0,790] | −2,377 bỏ 0610 |
| AM − D1 | +2,164 | +0,02395% | 3/14 | 1 | [−0,358 đến +4,037] | +3,286 bỏ 0610 |

| So sánh | Δ energy | Δ carbon | Δ comfort | Δ quạt (W) | Δ lạnh (W) |
|---|---:|---:|---:|---:|---:|
| D1 − v23c | −0,685 | −0,152 | −5,131 | +8,07 | −12,72 |
| AM − v23c | +2,354 | +0,617 | −6,776 | +12,15 | −2,32 |
| AM − D1 | +3,039 | +0,769 | −1,644 | +4,08 | +10,40 |

AM giảm phạt tiện nghi nhiều hơn D1, nhưng chi phí năng lượng và carbon tăng tổng cộng 3,808, lớn hơn phần giảm phạt 1,644. So với D1, AM giảm 46,44 người·K·phút nóng và tăng 5,01 người·K·phút lạnh mỗi ca. Các chỉ số này có trọng số số người, khác K·phút toàn phòng trong log T6.

Áp quy tắc T6 riêng từng ca nếu Δ comfort > 0,25 × max(0, −Δ energy − Δ carbon) + 10⁻¹² theo thang điểm gốc. AM vi phạm tại 0610/denver_1 so với cả v23c và D1. So với v23c, phạt tăng 7,144 và energy + carbon tăng 7,711. Cũng ở Denver, D1 giảm phạt 1,665 nhưng tổng điểm tăng 3,956 (+0,02132%), mức tăng lớn nhất của D1. Tại 0630/singapore_2, AM mất 17,716 so với D1. Ngược lại, AM tốt hơn D1 20,035 tại 0610/phoenix_7.

## Điểm thay đổi vào lúc nào?

Mã đã gửi dùng cùng mục tiêu cộng 0,025 K trong bốn giờ đầu. Sau đó D1 nhắm tới −0,015 K và AM nhắm tới 0 K. Cả hai giữ giới hạn 0,01 K/bước và vùng chết 0,003 K. AM có thể còn hiệu chỉnh nhỏ sau 10h. Trạng thái nhiệt và trạng thái policy tiếp tục từ bước trước. Vì vậy chênh lệch buổi sáng giữa D1 và AM có thể phản ánh tác động của ngày trước. AM không phải phép thử chỉ nới biên muộn.

| Khung giờ | D1 − v23c trên T6 | D1 − v23c trên dev | AM − v23c trên dev | AM − D1 trên dev |
|---|---:|---:|---:|---:|
| 00–06 | −1,009 | +1,251 | +1,428 | +0,177 |
| 06–10 | +8,801 | +20,374 | +19,801 | −0,573 |
| 10–19 | −16,791 | −27,593 | −25,034 | +2,560 |
| 19–24 | +0,006 | 0,000 | 0,000 | 0,000 |
| Cả ngày | −8,993 | −5,968 | −3,805 | +2,164 |

Trong 06–10h, D1 giảm phạt 3,690 nhưng energy và carbon tăng 24,064. Trong 10–19h, D1 giảm cả ba thành phần. Riêng 10–12h, AM mất 3,677 so với D1, một phần được bù lại vào 16–19h. Cả AM cũng tiết kiệm đáng kể sau 10h so với v23c. Vì vậy không thể quy toàn bộ lợi ích 10–19h cho việc nới biên. Để đo riêng giá trị của siết biên đầu ca cần thêm nhánh chỉ nới muộn trong một vòng độc lập.

### Đóng góp từng giờ vào Δ cả lượt

Mỗi ô bằng tổng chênh lệch −reward của các bước trong giờ đó chia 8.640 rồi trung bình 14 ca, gồm cả ngày nghỉ. Các hàng cộng lại thành Δ cả lượt trước làm tròn. Giờ theo timestamp đầu bước, lịch cấu hình 06–19h ở cả 14 ca. Khung giờ không đồng nghĩa với phòng đang có người.

| Giờ | D1 − v23c | AM − v23c | AM − D1 |
|---|---:|---:|---:|
| 00–01 | +0,000 | +0,000 | +0,000 |
| 01–02 | +0,000 | +0,000 | +0,000 |
| 02–03 | -0,001 | -0,001 | +0,001 |
| 03–04 | +0,141 | +0,165 | +0,025 |
| 04–05 | +0,222 | +0,527 | +0,305 |
| 05–06 | +0,890 | +0,737 | -0,153 |
| 06–07 | +6,066 | +5,933 | -0,133 |
| 07–08 | +5,496 | +5,307 | -0,189 |
| 08–09 | +4,607 | +4,485 | -0,122 |
| 09–10 | +4,205 | +4,076 | -0,129 |
| 10–11 | -7,758 | -5,552 | +2,206 |
| 11–12 | -4,841 | -3,370 | +1,471 |
| 12–13 | -3,628 | -2,828 | +0,800 |
| 13–14 | -2,502 | -2,239 | +0,262 |
| 14–15 | -2,875 | -2,673 | +0,202 |
| 15–16 | -2,284 | -2,313 | -0,029 |
| 16–17 | -2,822 | -3,588 | -0,766 |
| 17–18 | -0,748 | -1,664 | -0,916 |
| 18–19 | -0,135 | -0,805 | -0,670 |
| 19–20 | +0,000 | +0,000 | +0,000 |
| 20–21 | +0,000 | +0,000 | +0,000 |
| 21–22 | +0,000 | +0,000 | +0,000 |
| 22–23 | +0,000 | +0,000 | +0,000 |
| 23–24 | +0,000 | +0,000 | +0,000 |

### Theo ca

| Ca | D1 − v23c | AM − v23c | AM − D1 |
|---|---:|---:|---:|
| 0601/atlanta_4 | -11,284 | -1,817 | +9,467 |
| 0601/minneapolis_4 | -3,750 | -1,769 | +1,982 |
| 0603/atlanta_4 | -2,407 | +0,116 | +2,524 |
| 0603/minneapolis_4 | -5,468 | -2,248 | +3,220 |
| 0610/denver_1 | +3,956 | +14,855 | +10,899 |
| 0610/phoenix_7 | -19,557 | -39,592 | -20,035 |
| 0611/phoenix_7 | -6,981 | -2,952 | +4,028 |
| 0630/fairbanks_6 | -11,841 | -21,881 | -10,040 |
| 0630/singapore_2 | -12,135 | +5,582 | +17,716 |
| 0631/fairbanks_6 | -3,275 | -2,662 | +0,613 |
| 0700/atlanta_4 | +2,245 | +9,890 | +7,645 |
| 0700/minneapolis_4 | -4,900 | -5,643 | -0,743 |
| 0701/atlanta_4 | -4,241 | -2,832 | +1,409 |
| 0701/minneapolis_4 | -3,919 | -2,313 | +1,606 |

## Đối chiếu train và giới hạn diễn giải

[T6 của task D](v23c_margin.md) ghi D1 thắng 16/20 lượt, giảm 0,06175% theo trọng số đều và 0,08420% theo trọng số mùa đông chuẩn hóa từ v23c. Ba vi phạm nằm ở cả hai seed của 1011/singapore_3 và seed 73001 của 1017/phoenix_4. AM chưa có kết quả T6. D1 cải thiện trên cả hai tập nhưng nguồn lợi thay đổi. Trên train, energy + carbon giảm 6,661 và comfort giảm 2,332. Trên dev, comfort đóng góp khoảng 86% mức cải thiện. Các ca và seed khác nhau, nên 0/14 vi phạm dev chưa chứng minh các ca rủi ro trên train đã được xử lý.

Ước lượng khoảng 95% bằng bootstrap ghép 20.000 lần, seed 42, lấy lại 8 tòa có hoàn lại, giữ mọi thời tiết của mỗi tòa và tính trung bình theo ca. Bỏ tòa tốt nhất theo Δ trung bình thời tiết của tòa đó. Chỉ một seed dev, không suy diễn điểm public. Thời gian đo trung bình của D1 và AM lần lượt thấp hơn v23c 9,36 và 25,08 giây/lượt. Các lượt chạy song song hai worker nên không dùng chênh lệch thời gian này để xếp hạng policy.

## Kiểm tra và tái lập

Đã đọc 7/7 ZIP từ thư mục chung dev14, đối chiếu 84 JSON với 84 NPZ, mỗi lượt 8.640 bước seed 71004. Đã kiểm tra CRC, lịch phân lô, phiên bản, SHA hình học, initial_sha, occupancy_sha, zone_sha, giờ, thứ, số người và tổng thành phần reward. Ba nhánh phân tích có 42 lượt. Không có cặp trùng toàn bộ hành động. D1 đổi biên 3.249.253 phòng-bước và AM đổi 1.104.436 phòng-bước. Gói mã và dữ liệu SHA-256 `2d6d80d9475dcaeb17ea7020144df704b9a9c9e1ac8f2ff2a7ab21d5a8496fdc`.

- [CSV 42 cặp so sánh](dev14_D_pairs.csv) dùng thang điểm gốc, margin_changes là số phòng-bước đổi biên của nhánh đầu.
- [CSV 1.008 hàng theo ca và giờ](dev14_D_hours.csv) dùng thang điểm gốc, hot và cold tính theo người·K·phút. Quạt và lạnh là đóng góp vào chênh lệch W trung bình toàn lượt.
- [Mã phân tích](../../research/energy/v23c_margin/dev14/dev14_D.py) chỉ đọc dữ liệu đã tải. Chạy từ gốc worktree với Python và NumPy.

```powershell
python -X utf8 -m unittest research.energy.v23c_margin.dev14.test_dev14_D
python -X utf8 -m research.energy.v23c_margin.dev14.dev14_D
```
