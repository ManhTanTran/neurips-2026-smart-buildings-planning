# Dev14 G · Tác động lên sưởi của sáu nhánh

**AM có rủi ro sưởi lớn nhất.** Ở 0610/denver_1, AM dùng thêm 85,51 kWh khí đốt trong khung phục hồi nhưng vẫn tăng 52,37 K·phút·người thiếu nhiệt. Cả lượt tăng 72,77 K·phút·người (+0,35%). **A ít rủi ro nhất trên dữ liệu này** vì không tăng thiếu nhiệt ở bất kỳ ca nào và giảm khí đốt trung bình. Tại Denver, A phát lệnh giống hệt v23c, nên chưa có bằng chứng A cải thiện phục hồi mùa đông.

Nếu chỉ xét phần điểm phục hồi của nhóm lạnh, **D1** tăng nhiều nhất (+18,40 × 10⁻⁶), sát AM (+17,31 × 10⁻⁶). AD và ADB giảm điểm phục hồi trung bình nhóm nhưng vẫn tăng khí đốt và thiếu nhiệt ở Denver. Ưu tiên A khi cần tránh tăng thiếu nhiệt. Nếu chọn AD hoặc ADB vì mục tiêu khác, cần theo dõi riêng Denver 06–10h.

## Số đo và phạm vi

Đã kiểm tra 7 ZIP, 84 cặp JSON/NPZ, 725.760 bước. Mỗi ca có 6 nhánh, seed 71004, 8.640 bước 5 phút. CRC, tên ca, phiên bản, độ dài, từng thành phần điểm và tổng thiếu nhiệt khớp. Sáu nhánh trùng initial_sha, occupancy_sha, zone_sha, giờ, thứ và số người từng bước trong cùng ca. Gói mã 2d6d80d9475dcaeb17ea7020144df704b9a9c9e1ac8f2ff2a7ab21d5a8496fdc. Chỉ phân tích dữ liệu đã có.

- Nhóm lạnh theo địa lý gồm 4 Minneapolis_4 (từ 14/05), 2 Fairbanks_6 (từ 30/07) và 1 Denver_1 (từ 15/01 năm 2023). Denver chiếm 99,97% thiếu nhiệt có người của v23c trên toàn dev14. Kết quả về thiếu nhiệt phụ thuộc rất mạnh vào một ca và một seed.
- Khung phục hồi quy ước 03–10h thứ Hai đến thứ Sáu theo giờ mô phỏng, gồm tối đa ba giờ trước mốc tiện nghi 06h và bốn giờ sau. Tính các bước hiện có trong 30 ngày. Không lọc ngày lễ. Kiểm tra bổ sung chỉ giữ buổi có gas_w > 0 ít nhất một bước trong khung ở v23c, dùng cùng mặt nạ cho cả sáu nhánh.
- Gas là tổng gas_w chia 12.000, đơn vị kWh đầu vào. Thiếu nhiệt là 5 lần tổng cold, tức độ hụt dưới cận sưởi từng phòng nhân số người và số phút. Điểm khung là tổng âm reward trong khung chia 8.640, gồm cả làm mát và các tải khác. Đây là đóng góp vào điểm cả lượt, không phải chi phí tiền riêng cho sưởi. Phạt tiện nghi gồm nóng lẫn lạnh.
- Trung bình đều theo ca. Các bảng dùng Δ = nhánh − v23c, dương là tăng. Điểm Δ nhân 10⁶ để dễ đọc. Gas và thiếu nhiệt là tổng mỗi lượt trong khung, không chia số buổi.

## Bảy ca khí hậu lạnh

Nền v23c trung bình mỗi ca dùng 10.670,54 kWh và thiếu 2.931,34 K·phút·người cả lượt, điểm 0,00710846. Riêng 03–10h ngày thường là 7.978,47 kWh, 1.767,47 K·phút·người và 0,00339865 điểm.

| Nhánh | Δ gas 03–10 | Δ thiếu 03–10 | Δ điểm 03–10 | Δ điểm buổi có gas | Δ gas cả lượt | Δ thiếu cả lượt | Δ điểm cả lượt |
|---|---:|---:|---:|---:|---:|---:|---:|
| v23c | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| D1 | +11,43 | +3,860 | +18,40 | +9,13 | +2,58 | +0,313 | −4,17 |
| AM | +13,47 | +7,428 | +17,31 | +9,10 | +3,05 | +10,341 | −3,09 |
| A | −2,47 | −0,0003 | −53,82 | −5,36 | −1,78 | −0,0003 | −74,85 |
| AD | +8,91 | +3,860 | −38,26 | +3,24 | +0,78 | +0,312 | −77,40 |
| ADB | +9,34 | +3,869 | −36,44 | +2,86 | +1,20 | +0,321 | −75,02 |

Khi chỉ giữ buổi nền có gas, lợi ích điểm buổi sáng của AD và ADB đổi dấu. A vẫn giảm điểm nhưng mức giảm nhỏ hơn nhiều. Trong 06–10h, D1 và AM tăng gas ở cả 7/7 ca. Với A, phần điểm 03–06h tăng 16,25 rồi 06–10h giảm 70,07. Chỉ nhìn một nửa khung sẽ đánh giá sai tổng chi phí.

## Từng khí hậu trong 03–10h ngày thường

Mỗi ô ghi Δ kWh / Δ K·phút·người / Δ điểm × 10⁶. Dòng nền ghi giá trị tuyệt đối của gas và thiếu nhiệt.

| Nhánh | Denver (1) | Minneapolis (4) | Fairbanks (2) |
|---|---:|---:|---:|
| v23c | 45.948,35 / 12.367,64 | 2.356,49 / 1,17 | 237,50 / 0 |
| D1 | +70,14 / +27,40 / +23,35 | +2,17 / −0,095 / +22,62 | +0,58 / 0 / +7,47 |
| AM | +85,51 / +52,37 / +31,61 | +2,12 / −0,095 / +20,50 | +0,15 / 0 / +3,77 |
| A | 0 / 0 / 0 | −4,33 / −0,0005 / −86,44 | +0,02 / 0 / −15,51 |
| AD | +70,14 / +27,40 / +23,35 | −2,14 / −0,096 / −68,95 | +0,42 / 0 / −7,67 |
| ADB | +70,14 / +27,40 / +23,35 | −1,49 / −0,080 / −63,95 | +0,58 / 0 / −11,30 |

Ở Denver, action_sha của D1, AD và ADB trùng nhau. A trùng v23c. Cả sáu đều ghi lead_changes bằng 0. Không quy phần tăng ở Denver cho thay đổi lịch của A. Ở Fairbanks mùa hè, cả sáu đều không ghi nhận thiếu nhiệt có người, kể cả ngoài khung.

## Denver theo giờ

| Giờ ngày thường | Δ gas AM | Δ thiếu AM | Δ điểm AM | Δ gas D1/AD/ADB | Δ thiếu D1/AD/ADB | Δ điểm D1/AD/ADB |
|---|---:|---:|---:|---:|---:|---:|
| 03–06 | +39,08 | −0,05 | +8,66 | +28,09 | −0,22 | +5,80 |
| 06–07 | +1,94 | +12,40 | +6,23 | +0,10 | +8,45 | +3,62 |
| 07–08 | +5,51 | +13,54 | +4,71 | +3,40 | +10,23 | +3,53 |
| 08–09 | +2,06 | +14,34 | +2,87 | +1,03 | +6,13 | +1,75 |
| 09–10 | +36,91 | +12,15 | +9,13 | +37,52 | +2,82 | +8,65 |
| 10–19 | −71,38 | +20,40 | −16,76 | −56,57 | −24,83 | −19,40 |

AM tăng thiếu nhiệt mạnh nhất lúc 08–09h. Chi phí tăng mạnh nhất lúc 09–10h. Trong 10–19h, D1/AD/ADB bù được phần lớn thiếu nhiệt tăng trước đó, còn AM tăng thêm. Cả lượt Denver, AM tăng 14,16 kWh và 14,85 × 10⁻⁶ điểm, D1/AD/ADB tăng 13,59 kWh và 3,96 × 10⁻⁶ điểm.

## Kiểm tra toàn bộ dev14

| Nhánh | Δ gas cả lượt | Δ thiếu cả lượt | Số ca tăng thiếu | Δ điểm 03–10 ngày thường | Δ điểm cả lượt |
|---|---:|---:|---:|---:|---:|
| D1 | +1,53 | +0,155 | 1/14 | +21,63 | −5,97 |
| AM | +1,78 | +5,169 | 1/14 | +21,23 | −3,80 |
| A | −1,50 | −0,017 | 0/14 | −49,82 | −125,47 |
| AD | +0,13 | +0,144 | 2/14 | −31,87 | −117,57 |
| ADB | +0,23 | +0,151 | 2/14 | −31,98 | −118,18 |

Ngoài Denver, chỉ 0610/phoenix_7 tăng thiếu nhiệt với AD (+0,0835) và ADB (+0,1263). Mức tăng nhỏ nhưng cho thấy cần tách số ca bị ảnh hưởng khỏi mức độ nặng nhất. Không suy rộng sang mùa đông Minneapolis, Fairbanks hay điểm public.

## Tái kiểm tra

[CSV từng ca](dev14_G_cases.csv) có 4.704 dòng dữ liệu. [CSV tổng hợp](dev14_G_summary.csv) có 3.024 dòng. Cột d_ là chênh lệch so với v23c, điểm trong CSV giữ nguyên thang. h00–h23 dùng tất cả các ngày, wd00–wd23 chỉ ngày thường, 03-10_gas giữ cả buổi có gas ở nền. Các cửa sổ chồng nhau nên không cộng các dòng tùy ý.

[Mã phân tích](../../research/energy/v23c_heating/dev14_g.py) và [ba kiểm thử giả](../../research/energy/v23c_heating/test_dev14_g.py) chạy từ gốc worktree bằng Python với NumPy và pandas. Đối số tùy chọn của dev14_g.py là thư mục dev14.
