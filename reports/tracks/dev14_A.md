# A early so với v23c trên dev_14

**Giữ A làm ứng viên độc lập, kiểm tra rủi ro nóng buổi chiều trước khi thay v23c.** Trên 14 ca, A giảm điểm trung bình từ 0,009040629 xuống 0,008915162, tương ứng **−1,3878%**. A thắng 12 ca, hòa Denver và thua tại 0610/phoenix_7. Tính theo 8 tòa, 7 tòa cải thiện. Đây là kết quả dev với một seed. Không suy ra thay đổi public.

## Chi phí trước ca có lặp lại?

**Có.** Điện quạt, làm lạnh và bơm trước ca tăng từ 1.023,67 lên 1.483,50 kWh mỗi lượt 30 ngày, tăng **44,92%** so với **47,39%** trên [T6](v23c_lead.md). Bình quân tăng 15,33 kWh/ngày trên dev và 9,56 trên T6, với tập tòa và thời tiết khác nhau. Điện trước ca tăng ở 13 ca đổi lệnh. Điểm trước ca tăng ở 12 ca, giảm nhẹ ở 0603/minneapolis_4. Mức tăng điểm tương đối là 23,03% trên dev so với 3,61% trên T6.

Riêng 05–06h, điện tăng 25,89 kWh (+3,27%) và điểm tăng 0,000007797 (+1,40%). Khoảng 94,4% điện tăng thêm trước ca nằm ở 02:30–05:00. Đến 10h, phần tiết kiệm buổi sáng đã vượt chi phí tăng trước ca xét trên trung bình 14 lượt. Trên T6, hai khoảng này cộng lại vẫn tăng 0,00002036 điểm. Điện cả kỳ dev giảm từ 18.747,37 xuống 18.528,19 kWh, tức −219,18 kWh (−1,17%).

| Đóng góp vào điểm bình quân toàn kỳ | v23c | A | Δ A − v23c |
|---|---:|---:|---:|
| Trước ca, 02:30–06:00 thứ Hai đến thứ Sáu | 0,000813975 | 0,001001443 | +0,000187468 |
| 06–10h mọi ngày | 0,003071007 | 0,002833728 | −0,000237280 |
| Các giờ còn lại | 0,005155646 | 0,005079992 | −0,000075654 |
| **Toàn kỳ** | **0,009040629** | **0,008915162** | **−0,000125466** |

Tách theo thành phần, năng lượng giảm 0,000085739, carbon giảm 0,000021256 và phạt tiện nghi giảm 0,000018471 (−5,48%). Phạt tiện nghi 06–08h ngày thường giảm 8,02%. Điểm 10–18h giảm 0,000077593, còn 18–24h tăng 0,000001939. Các khung con đã nằm trong tổng, không cộng thêm.

## Ngày can thiệp tiềm năng và hôm sau

Mỗi lượt bắt đầu lúc 06h Chủ nhật, kết thúc sau 30 ngày. Có 22 cửa sổ trước ca theo lịch và 20 cặp ngày thường D với hôm sau D+1 đủ 24 giờ ở mỗi ca. Trên 280 cặp, Δ trung bình ngày D là **−0,000168724**, ngày D+1 là **−0,000113713**. Điểm mỗi ngày chia 288 bước. D+1 có thể có can thiệp mới, các cặp liền nhau chồng lấn. Không cộng hai mức giảm hoặc gán toàn bộ D+1 cho lần chạy sớm hôm trước.

Trong 00:00–02:30 hôm sau, trước cửa sổ mới, cả 280 cặp có Δ điểm bằng 0. Nhiệt độ phòng trung bình vẫn thấp hơn 0,025 K. Cả 56 ngày thứ Bảy sau thứ Sáu cũng có Δ điểm bằng 0. Chưa thấy chi phí trả lại trong hai phép kiểm này. NPZ chỉ kèm số bước đổi lịch toàn lượt trong JSON, không có thời điểm từng lệnh hay cờ ngày nghỉ. Phân tích dùng cửa sổ theo lịch thứ Hai–thứ Sáu, không khẳng định mọi ngày đều kích hoạt.

## Khác biệt giữa khí hậu và tòa

Các cột điểm dưới đây dùng Δ × 10⁶. Số âm có lợi. Ba cửa sổ đầu cộng thành cả kỳ trước làm tròn. D+1 tính riêng trên 20 ngày đủ mỗi ca. Δ % là tỷ lệ giữa chênh lệch điểm trung bình và điểm nền trung bình cùng nhóm. Mỗi ca có trọng số bằng nhau.

### Theo khí hậu

| Nhóm | Ca | Δ % | Trước ca | 06–10h | Còn lại | Cả kỳ | Δ kWh trước ca | D+1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| atlanta | 4 | -1,683 | +356,3 | -439,4 | -104,1 | -187,2 | +965,1 | -225,4 |
| denver | 1 | +0,000 | +0,0 | +0,0 | +0,0 | +0,0 | +0,0 | +0,0 |
| fairbanks | 2 | -1,304 | +8,8 | -24,3 | -17,6 | -33,1 | +19,6 | -30,7 |
| minneapolis | 4 | -1,752 | +24,0 | -110,5 | -28,0 | -114,4 | +54,3 | -92,8 |
| phoenix | 2 | +0,126 | +47,7 | -52,3 | +13,5 | +8,9 | +176,7 | -2,6 |
| singapore | 1 | -2,747 | +990,0 | -969,2 | -522,5 | -501,7 | +1967,6 | -252,4 |

### Theo tòa

| Nhóm | Ca | Δ % | Trước ca | 06–10h | Còn lại | Cả kỳ | Δ kWh trước ca | D+1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0601 | 2 | -1,669 | +152,5 | -337,4 | +6,0 | -178,9 | +404,6 | -144,4 |
| 0603 | 2 | -1,099 | +160,0 | -156,8 | -80,6 | -77,4 | +637,1 | -90,7 |
| 0610 | 2 | +0,129 | +29,7 | -26,5 | +14,9 | +18,2 | +69,9 | +4,6 |
| 0611 | 1 | -0,428 | +35,9 | -51,7 | -2,8 | -18,6 | +213,6 | -14,5 |
| 0630 | 2 | -2,579 | +501,0 | -505,0 | -279,5 | -283,4 | +995,5 | -159,6 |
| 0631 | 1 | -0,073 | +5,7 | -7,9 | +1,3 | -1,0 | +15,8 | +5,3 |
| 0700 | 2 | -2,264 | +310,7 | -471,3 | -123,4 | -284,1 | +505,3 | -312,5 |
| 0701 | 2 | -1,257 | +137,5 | -134,1 | -66,2 | -62,9 | +491,7 | -88,9 |

### Theo từng ca

| Nhóm | Ca | Δ % | Trước ca | 06–10h | Còn lại | Cả kỳ | Δ kWh trước ca | D+1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0601/atlanta\_4 | 1 | -1,440 | +261,5 | -474,5 | +19,9 | -193,0 | +692,7 | -166,4 |
| 0601/minneapolis\_4 | 1 | -2,053 | +43,6 | -200,4 | -8,0 | -164,8 | +116,4 | -122,4 |
| 0603/atlanta\_4 | 1 | -1,455 | +320,9 | -291,8 | -157,1 | -127,9 | +1270,2 | -185,8 |
| 0603/minneapolis\_4 | 1 | -0,506 | -0,9 | -21,9 | -4,1 | -26,8 | +3,9 | +4,5 |
| 0610/denver\_1 | 1 | +0,000 | +0,0 | +0,0 | +0,0 | +0,0 | +0,0 | +0,0 |
| 0610/phoenix\_7 | 1 | +0,375 | +59,4 | -52,9 | +29,9 | +36,4 | +139,8 | +9,3 |
| 0611/phoenix\_7 | 1 | -0,428 | +35,9 | -51,7 | -2,8 | -18,6 | +213,6 | -14,5 |
| 0630/fairbanks\_6 | 1 | -1,753 | +12,0 | -40,8 | -36,4 | -65,2 | +23,5 | -66,7 |
| 0630/singapore\_2 | 1 | -2,747 | +990,0 | -969,2 | -522,5 | -501,7 | +1967,6 | -252,4 |
| 0631/fairbanks\_6 | 1 | -0,073 | +5,7 | -7,9 | +1,3 | -1,0 | +15,8 | +5,3 |
| 0700/atlanta\_4 | 1 | -2,299 | +572,9 | -768,6 | -170,1 | -365,7 | +931,7 | -440,7 |
| 0700/minneapolis\_4 | 1 | -2,203 | +48,5 | -174,1 | -76,8 | -202,4 | +78,9 | -184,4 |
| 0701/atlanta\_4 | 1 | -0,971 | +270,0 | -222,8 | -109,2 | -62,0 | +965,5 | -108,9 |
| 0701/minneapolis\_4 | 1 | -1,762 | +5,0 | -45,5 | -23,3 | -63,7 | +17,9 | -68,8 |

**Rủi ro tập trung ở 0610/phoenix_7.** Điểm tăng 0,3752%. Năng lượng và carbon cộng lại giảm 0,000004046 nhưng phạt tiện nghi tăng 0,000040450. Đây là ca duy nhất vượt ngưỡng T6 khi phần phạt tăng lớn hơn 25% phần tiết kiệm năng lượng và carbon. Tổng độ lệch nóng có trọng số số người tăng từ 917,12 lên 952,08 K·người·bước, lệch lạnh bằng 0 ở cả hai nhánh. Riêng 14–17h tăng 43,66 K·người·bước. Tòa 0611 cùng dải Phoenix lại giảm điểm 0,4279%. Nên kiểm tra diễn biến tải nhiệt sau buổi sáng trước khi quyết định sửa lịch. Không đủ cơ sở áp ngoại lệ theo khí hậu.

**Singapore** có mức điện trước ca tăng lớn nhất (+1.967,55 kWh) và mức giảm điểm cả kỳ lớn nhất (−2,7472%). Riêng 06–10h chưa bù hết, các giờ còn lại đóng góp thêm −0,000522. Kết quả một ca này không đại diện mọi tòa Singapore.

## Độ ổn định và kiểm tra dữ liệu

- Bootstrap ghép theo 8 tòa, lấy lại toàn bộ ca thuộc mỗi tòa được chọn, 20.000 lần với seed 71004. Khoảng 95% của Δ tương đối là **[−2,1193%, −0,5295%]**. Bỏ tòa tốt nhất 0630 còn −1,1375%. Bỏ lần lượt từng tòa cho kết quả từ −1,8237% đến −1,1375%. Khoảng này không đo bất định do thay seed người.
- Ghi nhận 4.479 bước đổi lịch và 13/14 ca đổi SHA hành động. Denver có cùng lệnh. Trung bình một lượt v23c 2.538,38 giây, A 2.532,80 giây, gồm cả simulator và chạy song song. Không kết luận A nhanh hơn.
- Bảy ZIP có 84 JSON và 84 NPZ. Kiểm tra đủ sáu nhánh mỗi ca, phiên bản gói, seed 71004, 8.640 bước, initial_sha, occupancy_sha, zone_sha, lịch, số người, tính hữu hạn và điểm thành phần. Chỉ dùng A early độc lập và v23c để so sánh. Mã lead trùng bản Task A sau chuẩn hóa xuống dòng. SHA-256 gói là `2d6d80d9475dcaeb17ea7020144df704b9a9c9e1ac8f2ff2a7ab21d5a8496fdc`.
- Điểm mỗi lượt bằng trị tuyệt đối của trung bình reward, sau đó trung bình đều 14 ca. Cửa sổ dùng mốc đầu bước, tính cả đầu và loại cuối. Điện quy đổi từ W theo bước 5 phút. Các tổng điện là kWh mỗi lượt. Kết quả toàn kỳ bao gồm các phần ngày ở hai đầu.
- Chạy từ gốc worktree với NumPy và pandas bằng `python -m unittest research.energy.v23c_lead.audit.test_dev14` rồi `python -m research.energy.v23c_lead.audit.dev14`. Mã chỉ đọc thư mục dev14 được chỉ định và ghi CSV tại worktree này.

[Tổng hợp theo nhóm](dev14_A_summary.csv) · [14 cặp](dev14_A_cases.csv) · [280 cặp ngày](dev14_A_days.csv) · [Mã phân tích](../../research/energy/v23c_lead/audit/dev14.py)
