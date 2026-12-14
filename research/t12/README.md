# T12 · Đã đóng ngày 14/12/2026

**Dừng P1, không làm Bước 2 hoặc Bước 3.** Không chạy thêm lượt T12 và không nộp notebook P1 đã đóng gói. Trên hai seed Minneapolis, P1 tăng điểm gộp 0,0342% so với v23c và 0,0647% so với nhóm a. [Báo cáo P1](p1_results/README.md) ghi đủ kết quả từng phòng và từng seed.

## Giới hạn công suất sưởi ở Minneapolis

**85,35% phạt tiện nghi 06–10 giờ của v23c xảy ra khi van sưởi mở hết** (độ mở ≥ 99,99%). Tỷ lệ tính theo phần phạt, không phải số bước. Bình quân hai seed, các mẫu này đóng góp 1.728,70 trong tổng số 2.025,52 µđ mỗi tuần. Dùng giờ đo reward, gồm 06:00 và loại 10:00. [Bảng P0](p0_results/tong_quan.csv)

Ở các phòng **17, 19, 23, 27, 30 và 40**, gió cấp sau dàn gia nhiệt VAV chạm trần **308,15 K (35 °C)** khi phòng còn lạnh. Khi đã chạm trần và lưu lượng gió giữ nguyên, tăng độ mở van không thể cấp thêm nhiệt. Luật dự phòng theo phòng có thể đổi thời điểm sưởi nhưng không tạo thêm công suất thiết kế. Dữ liệu không chứng minh toàn hệ thống luôn bão hòa.

| Phòng | v23c, số mẫu chạm trần / mẫu lạnh | P1, số mẫu chạm trần / mẫu lạnh |
|---|---:|---:|
| 17 | 55 / 214 | 54 / 209 |
| 19 | 96 / 317 | 100 / 313 |
| 23 | 56 / 170 | 58 / 175 |
| 27 | 208 / 384 | 202 / 384 |
| 30 | 121 / 262 | 117 / 262 |
| 40 | 44 / 304 | 42 / 306 |

Đối chiếu ngoại tuyến từ các tệp phòng đã lưu của P1, gồm hai seed và bốn ngày có người 21–24/02/2023. Cột `supply_k` đo **trước dàn**. Nhiệt độ sau dàn được tính lại bằng `supply_k + coil_w / (1,2 × 1006 × flow_m3_s)` khi có lưu lượng, theo cân bằng nhiệt của simulator. Đếm chạm trần trong sai số 0,001 K. Van mở hết và nhiệt độ chạm trần là hai chỉ báo riêng.

## Bằng chứng cho M1 của T15

Nhóm a chỉ trả `LEAD_BASE_HOURS` và `LEAD_HOURS_PER_K` về v6, giữ sáu hằng số còn lại của v23c. Thay đổi tính bằng 100 × (điểm a / điểm v23c − 1). Số âm là cải thiện.

| Ca | Seed | v23c | Nhóm a | Thay đổi |
|---|---|---:|---:|---:|
| 1015 / Minneapolis 2 | 73001 và 73002, gộp | 0,03747702 | 0,03746560 | −0,03% |
| 1015 / Phoenix 5 | 74112 | 0,03223306 | 0,03212432 | −0,34% |
| 1028 / Singapore 4 | 74112 | 0,02344614 | 0,02340084 | −0,19% |

**Nhóm a gần như hòa ở Minneapolis** (−0,03%, riêng hai seed lần lượt +0,0211% và −0,0804%) **và có lợi ở cả hai ca nóng**. Đây là bằng chứng thực nghiệm cho hướng M1 của T15. Mỗi ca nóng chỉ có một seed, chưa đủ để kết luận lợi ích trên các thời tiết hay lịch người khác. [Dữ liệu từng thành phần](diem_reward_micro.csv) · [Phân tích nhóm a–d](bao_cao_abcd.md)

## Hồ sơ Bước 1

**[Báo cáo cuối Bước 1 và bảng theo giờ đo reward](bao_cao_abcd.md)** gồm 4 nhóm a–d, 2 seed Minneapolis và 2 ca recovery bổ sung. Các số liệu theo giờ bên dưới dùng giờ phát lệnh của phiên đầu, sớm hơn giờ đo 5 phút.

Nhánh `track/t12` tạo từ `origin/main` tại `17d5506682eaa16fb33f25d783dd007bf28ca3b7`. [Phiên bản 1 trên Kaggle CPU](https://www.kaggle.com/code/tantranmanh/t12-buoc1-cpu/versions/1) đã kết thúc với lỗi đường dẫn ở Minneapolis. Đã tải đủ 16 tệp kết quả recovery. Chưa triển khai M. Điểm công khai 0,00936 của v23c do người dùng cung cấp, không dùng để so với điểm recovery.

## Kết quả recovery · 10 ngày · seed 74112

v23c giảm điểm ở 7/8 ca. Phạt tiện nghi tăng 47,85%, tiêu hết 75,05% phần tiết kiệm năng lượng và carbon. Chênh lệch dưới đây là v23c trừ v6. Trung bình tính trên cùng 23.040 bước mỗi bộ điều khiển. Đây là tập phát triển.

| Bộ điều khiển | Điểm | Tiện nghi | Năng lượng | Carbon |
|---|---:|---:|---:|---:|
| v6 | 0,018017345 | 0,000335162 | 0,011337310 | 0,006344873 |
| v23c | 0,017964023 | 0,000495539 | 0,011180924 | 0,006287561 |
| Thay đổi | −0,2959% | +47,85% | −1,38% | −0,90% |

| Ca | v6 | v23c | Δ điểm | Δ phạt/bước | Giờ tăng phạt mạnh nhất |
|---|---:|---:|---:|---:|---|
| 1006 / Atlanta 6 | 0,011263421 | 0,011225947 | −0,333% | +0,000003364 | 07–08 |
| 1007 / Singapore 1 | 0,012708223 | 0,012826034 | +0,927% | +0,000213664 | 07–08 |
| 1013 / Phoenix 3 | 0,012339592 | 0,012233345 | −0,861% | +0,000012800 | 06–07 |
| 1015 / Phoenix 5 | 0,032315354 | 0,032233058 | −0,255% | +0,000312114 | 06–07 |
| 1021 / Fairbanks 2 | 0,014781683 | 0,014600564 | −1,225% | −0,000023067 | 16–17 |
| 1022 / Atlanta 3 | 0,004962719 | 0,004939718 | −0,463% | +0,000002193 | 06–07 |
| 1028 / Singapore 4 | 0,023447890 | 0,023446135 | −0,007% | +0,000744934 | 18–19 |
| 1030 / Fairbanks 1 | 0,032319876 | 0,032207384 | −0,348% | +0,000017015 | 06–07 |

Tổng phạt tăng mạnh nhất lúc 06–07 (+0,451590), 07–08 (+0,380608) và 18–19 (+0,364852), cộng trên 8 ca trong 10 ngày. Tòa 1028 chiếm 58,06% mức tăng ròng, 1015 chiếm 24,33% và 1007 chiếm 16,65%. Tại 1028, phần tăng riêng giờ 18–19 là 0,330915, chiếm khoảng 91% mức tăng cùng giờ của cả tập. Phạt tăng gần triệt tiêu phần tiết kiệm của tòa này. Chỉ 1007 có tổng điểm xấu đi.

Đã kiểm tra 46.080 bước, đối chiếu lệnh v6 và chuỗi điểm từng bước với checkpoint gốc, kiểm tra quan sát đầu cùng số người giữa hai nhánh. Xem [từng thành phần](diem.csv), [tổng theo giờ](theo_gio.csv), [hiệu theo ca](chenh_lech_ca.csv) và [hiệu theo giờ](chenh_lech_gio.csv). Dữ liệu từng bước và nhật ký lưu tại `experiments/T12-step1/results`.

## Minneapolis · đã hoàn tất

Lần đầu thiếu tệp sơ đồ vì đường dẫn thừa tiền tố starter-kit/. Phiên riêng tư T12 ABCD đã sửa đường dẫn, kiểm tra bốn bước trước từng ca và hoàn tất 20 lượt dài. Tệp t12_minneapolis_cpu.ipynb là bản trung gian chưa chạy. Notebook thực tế là [t12_abcd_cpu.ipynb](t12_abcd_cpu.ipynb).

## Đối chứng v6 đã kiểm tra

Khớp SHA-256 gói nguồn, manifest, checkpoint và từng tệp NPZ. Đối chiếu mã ca, seed, số bước, dấu vân tay quan sát đầu và số người theo phòng, trung bình bốn cột với CSV T11. Điểm gộp v6 trên 23.040 bước là **0,018017344782067825**. Giờ tính theo đồng hồ mô phỏng lúc bắt đầu bước 5 phút. Cột cuối là giờ có tổng phạt lớn nhất trong 10 ngày.

| Ca | Phạt tiện nghi trung bình/bước | Tỷ trọng phạt của 8 ca | Giờ đỉnh |
|---|---:|---:|---:|
| 1006 / Atlanta 6 | 0,000000084 | <0,01% | 07–08 |
| 1015 / Phoenix 5 | 0,001177296 | 43,91% | 06–07 |
| 1007 / Singapore 1 | 0,000081739 | 3,05% | 07–08 |
| 1021 / Fairbanks 2 | 0,000026012 | 0,97% | 06–07 |
| 1022 / Atlanta 3 | 0,000000316 | 0,01% | 06–07 |
| 1013 / Phoenix 3 | 0,000000981 | 0,04% | 06–07 |
| 1028 / Singapore 4 | 0,000695588 | 25,94% | 18–19 |
| 1030 / Fairbanks 1 | 0,000699276 | 26,08% | 06–07 |

Khung 06–09 chiếm khoảng 47,14% phạt v6, riêng 06–07 chiếm 22,39%. Tòa 1028 có đỉnh muộn. 

## Thiết kế phiên đầu (lưu để đối chiếu)

Notebook `t12_buoc1_cpu.ipynb` gắn đầu ra chỉ đọc của `tantranmanh/t11-recovery-v6`. Gói ban đầu vượt giới hạn 1 MB và bị Kaggle từ chối. Phiên bản 1 dùng Base85 và đọc checkpoint từ đầu ra T11, kiểm tra lại SHA-256. Kaggle CPU, Internet để cài thư viện, Python 3.12, hai tiến trình đồng thời. Không phục vụ nộp bài. Gói dùng mã điều khiển từ các ô 2–8 (đếm từ 0) của v23c ở checkout chính, bỏ phụ thuộc lớp máy chủ. Các ô 2–7 trùng v6_rule. Cấu hình Minneapolis gốc T6 bắt đầu 19/02/2023 lúc 06 giờ, chỉ chuyển đường dẫn và đặt seed người cho từng ca. Sơ đồ tầng và vùng khớp từng byte với tòa 1015 trong recovery.

- 8 ca recovery × 2.880 bước, seed 74112. Chấm v23c. Dùng lại toàn bộ điểm v6 T11. Checkpoint chỉ có lead_scale cuối ca nên phát lại 8 lượt v6 bằng lớp gốc T11 trên Kaggle để lấy chuỗi. Yêu cầu khớp SHA-256 lệnh từng bước và khớp chính xác các chuỗi điểm, giờ, thứ, số người, độ lệch trước khi ghép.
- 1015 / Minneapolis 2 × 2.016 bước × hai seed 73001, 73002. Mỗi seed chạy v6, v23c và ba biến thể độc lập. Nhóm a trả LEAD_BASE_HOURS và LEAD_HOURS_PER_K về v6. Nhóm b trả BASE_MARGIN, MARGIN_SIGMA và COMFORT_W_PER_K. Nhóm c trả GAIN_RATE và DISTURBANCE_RATE. Cả ba giữ ELECTRIC_WEIGHT của v23c.
- Tổng cộng 18 lượt chấm mới và 8 lượt bổ sung dữ liệu. So sánh ghép cặp theo ca và seed, kiểm tra quan sát đầu cùng số người từng bước, cả tổng lẫn theo phòng. Nếu sai, dừng tổng hợp.

## Đọc kết quả

Mỗi NPZ có score, comfort, energy, carbon đã nhân trọng số, people, deviation_people (tổng độ lệch ngoài dải nhân số người từng phòng, đơn vị người·K), lead_scale sau quyết định, hour và weekday. Các thành phần có trọng số 0,6, 0,2 và 0,2. Điểm thấp hơn tốt hơn.

- `t12_ca.csv` có trung bình mỗi bước. `t12_gio.csv` có tổng theo giờ cùng số bước chịu phạt.
- `t12_v23c_tru_doi_chung.csv` có hiệu v23c trừ từng đối chứng. Comfort dương nghĩa là trả nhóm về v6 giúp giảm phạt. Xét riêng từng seed và kiểm tra đánh đổi năng lượng, carbon. Hiệu từng nhóm có thể tương tác nên không cộng để quy toàn bộ chênh lệch. Kết luận về nhóm chỉ trực tiếp áp dụng cho Minneapolis.
- `t12_manifest.json` lưu danh sách lượt và SHA-256. 

## Tái lập ngoại tuyến

Chạy `python research/t12/build.py` rồi `python research/t12/verify.py` trong worktree T12 với các thư mục nguồn hiện có. Kiểm tra đã qua với NumPy, nbformat và trình biên dịch Python 3.12 qua uv. Ba bảng được thử bằng dữ liệu giả trong thư mục tạm. Đã xác nhận môi trường Kaggle chạy hoàn tất 16 lượt recovery.

| Nguồn | SHA-256 |
|---|---|
| v23c | `e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e` |
| Manifest T11 | `c45d3e128a50d2b0fb9f3f8b1abbf40c37940aa469b73a33b18a370a65a192be` |
| Checkpoint v6 | `298e90639fa86b8119a692957867ce0bc2e265ac005076e2517149261fe2a9cf` |
| Notebook T12 | `6c92b3fcbe00eb5e9b74bfabad256c36d164ad9dbddfbfb7c0a6a3e86a0e23fb` |
