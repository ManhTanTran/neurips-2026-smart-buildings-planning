# T12 · Chẩn đoán bốn nhóm hằng số trên nền v23c

**Bước 1 đã hoàn tất.** Nhóm a giảm phạt sáng mạnh nhất ở Minneapolis. Nhóm d giảm phạt nhiều nhất tại Singapore, còn nhóm b đứng đầu tại Phoenix. Nếu xét tổng điểm, nhóm a có lợi ở ba trong bốn cặp ca và seed. Không có nhóm nào giảm tổng điểm ở cả bốn.

## Cách đọc

Mỗi lần chỉ trả một nhóm về v6 trên nền v23c. Nhóm a gồm LEAD_BASE_HOURS và LEAD_HOURS_PER_K. Nhóm b gồm BASE_MARGIN, MARGIN_SIGMA và COMFORT_W_PER_K. Nhóm c gồm GAIN_RATE và DISTURBANCE_RATE. Nhóm d chỉ có ELECTRIC_WEIGHT. Các hiệu riêng có thể tương tác, không cộng chúng để giải thích toàn bộ chênh lệch.

**Hiệu = v23c trừ nhánh trong bảng.** Số dương nghĩa là nhánh đó giảm chi phí. Đơn vị µđ bằng 0,000001 điểm trung bình cả ca. Mỗi khoản là tổng thành phần có trọng số trong khung chia cho toàn bộ 2.016 hoặc 2.880 bước, nhân một triệu. Lấy giờ đo reward bằng giờ lệnh cộng 5 phút, gồm mốc đầu và loại mốc cuối. Ba khung chính không bao phủ 19–04. Các khung phụ buổi sáng lồng nhau.

## Kết quả chính

- **1015 / Minneapolis 2.** Trả nhóm a giảm phạt 06–09 lần lượt 209,71 và 265,05 µđ. Riêng 06–08 giảm 170,47 và 211,17 µđ. Đổi lại, năng lượng cộng carbon tăng 586,10 và 561,58 µđ trong 04–06. Sau khi tính cả ngày, chi phí tăng ròng của hai thành phần này còn 328,51 và 338,23 µđ. Tổng điểm xấu đi 7,78 µđ ở seed 73001 và tốt lên 30,61 µđ ở 73002. Chỉ nhóm d cải thiện tổng điểm ở cả hai seed, nhưng mức giảm phạt 06–09 của d nhỏ hơn a.
- **1028 / Singapore 4.** Nhóm d giảm phạt 460,43 µđ, trong đó 379,6 µđ ở 09–19. Nhóm b giảm phạt 435,47 µđ với chi phí bổ sung thấp hơn nên giảm tổng điểm nhiều nhất, 100,34 µđ. Nhóm a chỉ giảm phạt 13,29 µđ.
- **1015 / Phoenix 5.** Nhóm b và d giảm phạt lần lượt 211,99 và 207,11 µđ, nhưng tăng tổng điểm 119,55 và 122,27 µđ. Nhóm a cùng giảm cả ba thành phần, tổng cộng 108,74 µđ. Nhóm c làm phạt tăng 85,56 µđ.
- **Giới hạn.** Phạt cao khi người đến và lợi ích của nhóm a ở Minneapolis phù hợp với giả thuyết cần khởi động sớm hơn. Không xác định được phòng nào lạnh, nóng hoặc thiết bị nào bão hòa từ log này. Không suy rộng tỷ lệ phương sai bốn seed sang hai seed T12. Nếu khảo sát tiếp, nên đo nhiệt độ, setpoint, dự báo và trạng thái van từng phòng trước khi thử tăng dự phòng. Chưa thay đổi policy hoặc triển khai M.

## Kiểm tra thực nghiệm

[Kaggle CPU riêng tư, phiên bản 1](https://www.kaggle.com/code/tantranmanh/t12-abcd-cpu/versions/1) hoàn tất 4 lượt thử nhóm d, mỗi lượt 4 bước, trước 20 lượt dài. Bốn bước thử khớp lệnh, lead_scale, giờ, số người, độ lệch và điểm của lượt dài. Hai seed Minneapolis chạy 6 nhánh × 7 ngày. Singapore và Phoenix chạy 4 nhánh × 10 ngày, dùng lại v6 và v23c. Tải độc lập lần hai cả bốn tệp đối chứng và đối chiếu SHA-256. Kiểm tra quan sát đầu, chuỗi tổng số người và SHA-256 số người theo phòng giữa các nhánh cùng ca, cùng seed.

Hai chuỗi v23c Minneapolis khớp 4.032 bước của phân tích v23c_seeds, gồm SHA-256 quan sát đầu, hành động và số người, từng thành phần điểm, nhiệt độ trung bình và độ lệch theo người. Phạt 06–10 là 1.441,91 và 2.609,14 µđ. Công thức 0,12 nhân độ lệch trung bình theo người, bằng 0 khi trống, sai số dưới 10⁻⁸.

## building_1015/minneapolis_2 · seed 73001

### Giá trị tuyệt đối cả ca (µđ)

| Giờ | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |
|---|---|---:|---:|---:|---:|
| Cả ca | v6 | 36882,15 | 1363,20 | 10622,76 | 24896,19 |
| Cả ca | v23c | 36867,81 | 2040,31 | 10352,95 | 24474,54 |
| Cả ca | a | 36875,59 | 1719,59 | 10444,60 | 24711,40 |
| Cả ca | b | 36784,57 | 1758,87 | 10457,46 | 24568,24 |
| Cả ca | c | 36818,43 | 1887,34 | 10393,05 | 24538,03 |
| Cả ca | d | 36829,54 | 1933,61 | 10390,31 | 24505,62 |

### Chênh lệch so với từng nhánh (µđ)

| Giờ | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |
|---|---|---:|---:|---:|---:|
| Cả ca | v6 | -14,34 | 677,11 | -269,80 | -421,64 |
| Cả ca | a | -7,78 | 320,72 | -91,65 | -236,86 |
| Cả ca | b | 83,24 | 281,44 | -104,51 | -93,70 |
| Cả ca | c | 49,38 | 152,97 | -40,10 | -63,49 |
| Cả ca | d | 38,27 | 106,70 | -37,36 | -31,08 |
| 04–06 | v6 | -686,60 | 0,00 | -236,05 | -450,55 |
| 04–06 | a | -586,10 | 0,00 | -185,17 | -400,93 |
| 04–06 | b | -77,39 | 0,00 | -32,99 | -44,41 |
| 04–06 | c | -203,96 | 0,00 | -69,09 | -134,87 |
| 04–06 | d | -29,52 | 0,00 | -12,45 | -17,06 |
| 06–09 | v6 | 459,46 | 304,78 | 25,27 | 129,40 |
| 06–09 | a | 519,13 | 209,71 | 99,74 | 209,68 |
| 06–09 | b | -44,99 | 60,51 | -47,29 | -58,22 |
| 06–09 | c | 111,19 | 81,37 | 7,75 | 22,07 |
| 06–09 | d | -14,68 | 14,93 | -14,73 | -14,89 |
| 09–19 | v6 | 627,17 | 372,33 | 60,37 | 194,47 |
| 09–19 | a | 432,66 | 111,02 | 99,82 | 221,82 |
| 09–19 | b | 218,93 | 220,93 | -20,03 | 18,02 |
| 09–19 | c | 137,84 | 71,60 | 20,29 | 45,95 |
| 09–19 | d | 82,97 | 91,77 | -9,91 | 1,12 |

## building_1015/minneapolis_2 · seed 73002

### Giá trị tuyệt đối cả ca (µđ)

| Giờ | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |
|---|---|---:|---:|---:|---:|
| Cả ca | v6 | 38119,60 | 2644,15 | 10610,75 | 24864,69 |
| Cả ca | v23c | 38086,23 | 3332,32 | 10341,49 | 24412,42 |
| Cả ca | a | 38055,62 | 2963,48 | 10431,83 | 24660,30 |
| Cả ca | b | 38091,24 | 3063,86 | 10459,68 | 24567,71 |
| Cả ca | c | 38114,58 | 3134,02 | 10413,69 | 24566,87 |
| Cả ca | d | 38065,02 | 3199,34 | 10386,62 | 24479,06 |

### Chênh lệch so với từng nhánh (µđ)

| Giờ | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |
|---|---|---:|---:|---:|---:|
| Cả ca | v6 | -33,37 | 688,17 | -269,27 | -452,27 |
| Cả ca | a | 30,61 | 368,85 | -90,35 | -247,88 |
| Cả ca | b | -5,01 | 268,47 | -118,19 | -155,29 |
| Cả ca | c | -28,35 | 198,31 | -72,21 | -154,45 |
| Cả ca | d | 21,21 | 132,99 | -45,14 | -66,64 |
| 04–06 | v6 | -645,32 | 0,00 | -222,82 | -422,50 |
| 04–06 | a | -561,58 | 0,00 | -177,67 | -383,91 |
| 04–06 | b | -44,66 | 0,00 | -23,14 | -21,52 |
| 04–06 | c | -176,09 | 0,00 | -60,51 | -115,58 |
| 04–06 | d | 3,21 | 0,00 | -2,57 | 5,78 |
| 06–09 | v6 | 531,17 | 358,93 | 32,84 | 139,40 |
| 06–09 | a | 572,59 | 265,05 | 98,68 | 208,86 |
| 06–09 | b | -29,37 | 70,89 | -44,16 | -56,10 |
| 06–09 | c | 166,43 | 135,40 | 7,48 | 23,55 |
| 06–09 | d | 33,96 | 56,80 | -11,75 | -11,09 |
| 09–19 | v6 | 447,65 | 329,24 | 26,55 | 91,87 |
| 09–19 | a | 345,66 | 103,80 | 81,16 | 160,70 |
| 09–19 | b | 35,88 | 197,58 | -59,88 | -101,81 |
| 09–19 | c | -69,83 | 62,90 | -33,43 | -99,30 |
| 09–19 | d | -63,55 | 76,19 | -44,30 | -95,44 |

## building_1028/singapore_4 · seed 74112

### Giá trị tuyệt đối cả ca (µđ)

| Giờ | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |
|---|---|---:|---:|---:|---:|
| Cả ca | v6 | 23447,89 | 695,59 | 18506,93 | 4245,37 |
| Cả ca | v23c | 23446,14 | 1440,52 | 17898,33 | 4107,28 |
| Cả ca | a | 23400,84 | 1427,23 | 17873,23 | 4100,38 |
| Cả ca | b | 23345,80 | 1005,05 | 18170,61 | 4170,14 |
| Cả ca | c | 23411,64 | 1177,41 | 18083,95 | 4150,28 |
| Cả ca | d | 23390,11 | 980,09 | 18227,18 | 4182,84 |

### Chênh lệch so với từng nhánh (µđ)

| Giờ | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |
|---|---|---:|---:|---:|---:|
| Cả ca | v6 | -1,75 | 744,93 | -608,60 | -138,09 |
| Cả ca | a | 45,29 | 13,29 | 25,11 | 6,90 |
| Cả ca | b | 100,34 | 435,47 | -272,27 | -62,86 |
| Cả ca | c | 34,49 | 263,11 | -185,62 | -43,00 |
| Cả ca | d | 56,03 | 460,43 | -328,85 | -75,56 |
| 04–06 | v6 | -282,24 | 0,00 | -231,50 | -50,74 |
| 04–06 | a | -137,76 | 0,00 | -113,01 | -24,75 |
| 04–06 | b | -6,46 | 0,00 | -5,30 | -1,16 |
| 04–06 | c | 6,88 | 0,00 | 5,65 | 1,23 |
| 04–06 | d | -18,39 | 0,00 | -15,08 | -3,31 |
| 06–09 | v6 | 136,36 | 171,61 | -28,85 | -6,41 |
| 06–09 | a | 220,09 | 10,63 | 171,36 | 38,11 |
| 06–09 | b | 46,78 | 74,66 | -22,89 | -4,98 |
| 06–09 | c | 2,13 | 42,15 | -32,83 | -7,20 |
| 06–09 | d | 51,07 | 80,82 | -24,45 | -5,30 |
| 09–19 | v6 | 177,82 | 573,32 | -320,63 | -74,87 |
| 09–19 | a | 2,87 | 2,66 | -0,51 | 0,71 |
| 09–19 | b | 64,36 | 360,82 | -240,53 | -55,92 |
| 09–19 | c | 24,12 | 220,96 | -159,57 | -37,26 |
| 09–19 | d | 32,24 | 379,61 | -282,05 | -65,32 |

## building_1015/phoenix_5 · seed 74112

### Giá trị tuyệt đối cả ca (µđ)

| Giờ | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |
|---|---|---:|---:|---:|---:|
| Cả ca | v6 | 32315,35 | 1177,30 | 25313,77 | 5824,29 |
| Cả ca | v23c | 32233,06 | 1489,41 | 24990,28 | 5753,37 |
| Cả ca | a | 32124,32 | 1440,67 | 24942,86 | 5740,80 |
| Cả ca | b | 32352,61 | 1277,42 | 25259,87 | 5815,32 |
| Cả ca | c | 32285,63 | 1574,97 | 24963,36 | 5747,30 |
| Cả ca | d | 32355,33 | 1282,30 | 25258,16 | 5814,87 |

### Chênh lệch so với từng nhánh (µđ)

| Giờ | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |
|---|---|---:|---:|---:|---:|
| Cả ca | v6 | -82,30 | 312,11 | -323,49 | -70,92 |
| Cả ca | a | 108,74 | 48,74 | 47,43 | 12,57 |
| Cả ca | b | -119,55 | 211,99 | -269,59 | -61,95 |
| Cả ca | c | -52,57 | -85,56 | 26,93 | 6,06 |
| Cả ca | d | -122,27 | 207,11 | -267,87 | -61,50 |
| 04–06 | v6 | -316,13 | 0,00 | -259,46 | -56,68 |
| 04–06 | a | -164,17 | 0,00 | -134,75 | -29,42 |
| 04–06 | b | -68,51 | 0,00 | -56,22 | -12,29 |
| 04–06 | c | 48,49 | 0,00 | 39,80 | 8,69 |
| 04–06 | d | -57,49 | 0,00 | -47,18 | -10,31 |
| 06–09 | v6 | 206,36 | 134,17 | 58,86 | 13,33 |
| 06–09 | a | 187,90 | 17,23 | 139,66 | 31,01 |
| 06–09 | b | -5,04 | 82,16 | -71,44 | -15,76 |
| 06–09 | c | -31,01 | -22,24 | -7,15 | -1,62 |
| 06–09 | d | 0,41 | 78,94 | -64,38 | -14,15 |
| 09–19 | v6 | 85,33 | 177,95 | -75,40 | -17,22 |
| 09–19 | a | 138,83 | 31,51 | 86,71 | 20,61 |
| 09–19 | b | -48,04 | 129,83 | -143,58 | -34,29 |
| 09–19 | c | -71,27 | -63,31 | -6,74 | -1,22 |
| 09–19 | d | -64,48 | 128,17 | -155,74 | -36,91 |

## Dữ liệu và tái lập

- [Điểm tuyệt đối từng khung theo giờ đo](diem_reward_micro.csv) và [hiệu từng thành phần theo giờ đo](hieu_reward_micro.csv), đơn vị µđ. Có thêm các khung 06–06:30, 06:30–07, 07–08, 06–08, 08–10, 06–10 và 17–19.
- [Điểm trung bình mỗi bước theo giờ lệnh](diem_khung.csv) và [hiệu theo giờ lệnh](hieu_khung.csv) để đối chiếu bảng Kaggle. Cột sum_ là tổng trong khung.
- [SHA-256 và nguồn dữ liệu](kiem_tra_abcd.csv). Các bảng gồm cả 8 ca recovery ban đầu. Tổng 36 lượt dài, 93.312 bước, không tính thử ngắn. Tệp NPZ nằm trong hai thư mục results và abcd-results dưới experiments/T12-step1.
- Chạy report_abcd.py rồi write_abcd.py để kiểm tra và tái lập từ các tệp đã tải cùng bản lưu v23c_seeds. Không khởi động simulator.
