# Dev14 H · Tương tác giữa khởi động sớm A và biên làm mát D1

**Ưu tiên A nếu dùng một cấu hình chung cho 14 ca này.** AD thắng cả hai nhánh đơn trong 9/14 ca nhưng thua A trung bình 0,0885%. Hai ca 0610/Phoenix và 0630/Singapore có mức tăng phạt tiện nghi đủ lớn để đảo dấu kết quả. Chưa đủ bằng chứng để chọn nhánh theo khí hậu.

## Kết quả ghép cặp

Điểm càng thấp càng tốt. Trung bình đều của 14 ca lần lượt là **A 0,0089151624**, AD 0,0089230555, D1 0,0090346601 và v23c 0,0090406285. Trong các bảng, chênh lệch dùng đơn vị 10⁻⁶ điểm. Tỷ lệ phần trăm tính trên trung bình của nhánh đối chiếu.

| So sánh | Δ điểm | Δ % | Năng lượng | Carbon | Tiện nghi | Thắng/hòa/thua | Khoảng 95% Δ điểm |
|---|---:|---:|---:|---:|---:|---:|---:|
| AD − v23c | −117,573 | −1,3005 | −86,507 | −21,375 | −9,692 | 12/0/2 | [−194,35 đến −34,28] |
| AD − A | +7,893 | +0,0885 | −0,767 | −0,119 | +8,779 | 9/0/5 | [−6,27 đến +22,31] |
| AD − D1 | −111,605 | −1,2353 | −85,821 | −21,223 | −4,560 | 12/1/1 | [−188,19 đến −28,29] |
| I = AD − A − D1 + v23c | +13,862 | — | −0,082 | +0,033 | +13,910 | 8/1/5¹ | [−1,25 đến +29,51] |

¹ Với I, số đếm theo dấu âm/bằng 0/dương. D1 riêng giảm 5,968 so với v23c, còn thêm D1 vào A lại tăng 7,893. I dương đo phần hụt so với tổng lợi ích riêng. AD thắng cả hai chỉ khi AD − A và AD − D1 cùng âm. Ví dụ 0611/Phoenix thắng cả hai dù I dương.

Bootstrap lấy lại mẫu 20.000 lần theo 8 tòa, giữ các ca cùng tòa đi chung và chia cho số ca được lấy. Khoảng AD − A và I đều chứa 0. Bỏ lần lượt từng tòa vẫn cho AD − A từ +2,518 đến +11,575 và I từ +8,181 đến +17,285. Nếu loại riêng hai ca bất lợi nhất kể trên, AD − A thành −3,468 và I còn +0,855. Đây là kiểm tra độ nhạy hậu nghiệm, giữ nguyên cả 14 ca trong kết luận.

## Theo giờ mô phỏng

| Nhóm | AD − v23c | AD − A | AD − D1 | I | I tiện nghi | Thắng cả hai |
|---|---:|---:|---:|---:|---:|---:|
| 00–06 | +185,794 | -1,674 | +184,543 | -2,925 | +0,005 | 0/14 |
| 06–10 | -217,664 | +19,616 | -238,038 | -0,758 | +0,403 | 1/14 |
| 10–18 | -89,397 | -11,803 | -61,939 | +15,655 | +11,051 | 11/14 |
| 18–24 | +3,694 | +1,754 | +3,829 | +1,889 | +2,451 | 2/14 |

Trung bình AD tốt hơn cả A và D1 trong từng giờ từ 10h đến trước 14h. Số ca thắng cả hai lần lượt 13, 13, 13 và 12. Từ 06–10h, AD giảm rõ so với D1 nhưng thua A ở từng giờ. Từ 15h đến trước 19h, AD thua cả hai trung bình từng giờ. Phần tương tác xấu nhất ở 16–17h (+4,868). Các số theo giờ là đóng góp vào điểm toàn ca. Không thể chuyển trực tiếp thành lịch đổi controller vì trạng thái nhiệt và bộ quan sát phụ thuộc lịch sử.

## Theo dải thời tiết

| Nhóm | AD − v23c | AD − A | AD − D1 | I | I tiện nghi | Thắng cả hai |
|---|---:|---:|---:|---:|---:|---:|
| atlanta_4 | -191,765 | -4,591 | -187,843 | -0,669 | -0,400 | 3/4 |
| minneapolis_4 | -114,683 | -0,249 | -110,173 | +4,260 | +0,092 | 3/4 |
| denver_1 | +3,956 | +3,956 | +0,000 | +0,000 | +0,000 | 0/1 |
| phoenix_7 | +44,356 | +35,473 | +57,625 | +48,742 | +59,991 | 1/2 |
| fairbanks_6 | -43,510 | -10,409 | -35,952 | -2,851 | +0,088 | 2/2 |
| singapore_2 | -425,878 | +75,782 | -413,744 | +87,917 | +75,814 | 0/1 |

AD thắng cả hai nhánh đơn ở cả hai ca Fairbanks và 3/4 ca cho từng dải Atlanta, Minneapolis. Lợi thế trung bình trước A tại Minneapolis chỉ 0,249. Cùng Phoenix nhưng 0610 thua cả hai, 0611 thắng cả hai. Denver có 0 bước đổi lead và AD trùng hash lệnh với D1. Denver và Singapore mỗi nơi chỉ có một tòa. Nhãn thời tiết lấy từ tên ca, không có chuỗi OAT trong NPZ.

## Theo tòa

| Nhóm | AD − v23c | AD − A | AD − D1 | I | I tiện nghi | Thắng cả hai |
|---|---:|---:|---:|---:|---:|---:|
| 0601 | -193,092 | -14,199 | -185,575 | -6,682 | -0,915 | 2/2 |
| 0603 | -83,647 | -6,279 | -79,709 | -2,342 | -0,454 | 2/2 |
| 0610 | +58,346 | +40,143 | +66,146 | +47,944 | +60,114 | 0/2 |
| 0611 | -24,023 | -5,385 | -17,042 | +1,595 | -0,245 | 1/1 |
| 0630 | -253,284 | +30,149 | -241,296 | +42,137 | +38,028 | 1/2 |
| 0631 | -6,331 | -5,336 | -3,056 | -2,061 | -0,067 | 1/1 |
| 0700 | -264,041 | +20,043 | -262,713 | +21,371 | +1,454 | 0/2 |
| 0701 | -72,116 | -9,246 | -68,035 | -5,166 | -0,701 | 2/2 |

Các tòa 0601, 0603 và 0701 đều thắng cả hai ở cả hai dải thời tiết được thử. Tòa 0700 thua A ở cả hai dải, chủ yếu do năng lượng cộng carbon tăng 24,492 tại Atlanta và 16,454 tại Minneapolis. Với 0610/Phoenix, riêng phạt tiện nghi tăng 80,084 so với A, trong đó tổng điểm AD − A khung 10–18h tăng 67,88. Với 0630/Singapore, phạt tiện nghi cả lượt tăng 66,084 so với A, tổng điểm tăng chủ yếu ở 06–10h (+41,30) và 18–24h (+37,56).

## Từng ca

| Nhóm | AD − v23c | AD − A | AD − D1 | I | I tiện nghi | Thắng cả hai |
|---|---:|---:|---:|---:|---:|---:|
| 0601/atlanta_4 | -215,887 | -22,859 | -204,603 | -11,574 | -2,079 | 1/1 |
| 0601/minneapolis_4 | -170,297 | -5,540 | -166,546 | -1,789 | +0,249 | 1/1 |
| 0603/atlanta_4 | -134,160 | -6,224 | -131,752 | -3,816 | -0,702 | 1/1 |
| 0603/minneapolis_4 | -33,134 | -6,335 | -27,666 | -0,867 | -0,206 | 1/1 |
| 0610/denver_1 | +3,956 | +3,956 | +0,000 | +0,000 | +0,000 | 0/1 |
| 0610/phoenix_7 | +112,735 | +76,331 | +132,292 | +95,888 | +120,228 | 0/1 |
| 0611/phoenix_7 | -24,023 | -5,385 | -17,042 | +1,595 | -0,245 | 1/1 |
| 0630/fairbanks_6 | -80,690 | -15,483 | -68,848 | -3,642 | +0,243 | 1/1 |
| 0630/singapore_2 | -425,878 | +75,782 | -413,744 | +87,917 | +75,814 | 0/1 |
| 0631/fairbanks_6 | -6,331 | -5,336 | -3,056 | -2,061 | -0,067 | 1/1 |
| 0700/atlanta_4 | -340,800 | +24,941 | -343,045 | +22,696 | +2,400 | 0/1 |
| 0700/minneapolis_4 | -187,282 | +15,146 | -182,382 | +20,046 | +0,508 | 0/1 |
| 0701/atlanta_4 | -76,213 | -14,223 | -71,972 | -9,982 | -1,218 | 1/1 |
| 0701/minneapolis_4 | -68,018 | -4,269 | -64,099 | -0,349 | -0,183 | 1/1 |

## Kiểm chứng và tái lập

Đọc 7 ZIP từ thư mục dev14/results do chat chính tải. Đã kiểm tra đủ 84 cặp JSON/NPZ, 725.760 bước, 14 ca × 6 nhánh × 8.640 bước, seed 71004. Khớp lịch phân lô, phiên bản gói, SHA ban đầu, lịch người toàn tòa và từng phòng, giờ, thứ và số người từng bước. Điểm và thành phần khớp giữa JSON và NPZ. Chỉ bốn nhánh v23c, A, D1, AD tham gia phép tính. AM và ADB chỉ được kiểm tra tính toàn vẹn.

Theo mã đóng gói, A chỉ cho phép khởi động làm lạnh sớm hơn, D1 đặt mục tiêu tăng biên 0,025 K trong bốn giờ đầu rồi giảm 0,015 K với giới hạn tốc độ và điều kiện có người. AD dùng cả hai. Đây là tương tác của toàn bộ quỹ đạo điều khiển. Một seed và phân bổ thời tiết khác nhau giữa các tòa hạn chế khả năng quy nguyên nhân hoặc suy rộng sang public.

[CSV 841 dòng](dev14_H.csv) gồm toàn tập, 14 ca, 8 tòa và 6 dải thời tiết, mỗi nhóm có điểm cả lượt, 4 khung và 24 giờ. CSV giữ đơn vị điểm gốc. Mỗi giờ cộng các giá trị −reward rồi chia 8.640, tổng 24 giờ bằng điểm toàn ca vì trung bình −reward dương. Không cộng lại các khung chồng nhau. wins_both đếm ca thắng cả hai, mean_beats_both so sánh hai trung bình, best_single_gap lấy AD trừ nhánh đơn tốt nhất từng ca rồi trung bình. Ngưỡng hòa 10⁻¹².

[Mã phân tích](../../research/energy/v23c_oat/dev14_H.py) và [ba kiểm thử giả](../../research/energy/v23c_oat/test_dev14_H.py) chạy từ gốc worktree.

```powershell
python -m unittest research.energy.v23c_oat.test_dev14_H
python research/energy/v23c_oat/dev14_H.py
```
