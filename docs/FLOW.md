# Luồng thử nghiệm và kết quả

<!-- Sinh tự động bằng python tools/build_flow.py. Nguồn gồm docs/experiments/flow.json và hvac/versions.json. -->

Cập nhật 14/12/2026. Điểm Kaggle càng thấp càng tốt.

## Tóm tắt

- **Bản chính là v23c + T11 1,5 K.** Với bài 59840485, **0.00934** là điểm tốt nhất trong các bản dùng hằng số do nhóm dò.
- Các bài thử với hằng số bên ngoài không nằm trong sổ này.
- Điểm thay đổi −6,7% so với Hot Loop (0.01001).
- Trong 40 thử nghiệm, có 20 đã kết luận hòa, loại hoặc dừng, 4 bài chờ điểm có mã nộp.
- PENDING khi chưa có mã bài chỉ ghi nhận thiếu điểm công khai. K2 là phép đo nội bộ.
- [Đối chiếu tập chấm và SHA-256](VERSIONS.md) · [Báo cáo T1–T15](../reports/tracks/README.md)

## Một ý tưởng đi qua những bước nào

```mermaid
flowchart LR
  A["Ý tưởng"] --> B["Đo trần tiết kiệm<br/>từ log có sẵn"]
  B -->|"Trần quá nhỏ"| X["Dừng, ghi lý do"]
  B -->|"Đáng thử"| C["So từng cặp với nền<br/>cùng kịch bản, cùng seed"]
  C -->|"Không có lợi"| X
  C -->|"Có lợi"| D["Đóng gói notebook<br/>đối chiếu lệnh"]
  D --> E["Nộp Kaggle"]
  E -->|"≤ 0.00932"| F["Làm nền mới"]
  E -->|"Ở giữa"| G["Hòa, giữ để ghép"]
  E -->|"≥ 0.00936"| H["Loại, ghi lý do"]
```

Ngưỡng tính từ v23c + T11 1,5 K. Chênh 0.00001 được coi là hòa.

## Các bản phát triển từ đâu

Mũi tên đi từ bản cha sang bản thử. Nhãn trên mũi tên ghi các thành phần bổ sung hoặc mốc so sánh. Số dưới tên là điểm Kaggle.

```mermaid
flowchart LR
  HL["<b>HL</b> · Hot Loop<br/>0.01001"]:::moc
  v0["<b>v0</b> · HBD nguyên bản<br/>0.00953"]:::moc
  v1["<b>v1</b> · Tách mô-đun<br/>0.00953 (kế thừa)"]:::moc
  v2["<b>v2</b> · Chốt khi quá nóng"]:::moc
  v3["<b>v3</b> · Tối ưu CMA-ES<br/>0.00944"]:::moc
  v4["<b>v4</b> · Tắt AHU cuối ca<br/>0.00953"]:::loai
  v6["<b>v6</b> · Xả gió mát trước giờ làm<br/>0.00941"]:::moc
  v6ML["<b>v6ML</b> · Học thời điểm xả gió<br/>0.00941"]:::hoa
  v8["<b>v8</b> · Nước nóng theo tải coil<br/>0.00944"]:::hoa
  v9["<b>v9</b> · Áp suất quạt trung gian<br/>0.00943"]:::hoa
  v7["<b>v7</b> · Ghép v4 với v6<br/>0.00950"]:::loai
  v10["<b>v10</b> · Ghép v8 với v6<br/>0.00941"]:::hoa
  T1["<b>T1</b> · Sưởi theo nhịp"]:::dung
  v12["<b>v12</b> · T2 · Khởi động từng AHU<br/>0.00940"]:::hoa
  T3["<b>T3</b> · Hạ sàn nhiệt đêm"]:::dung
  T4["<b>T4</b> · Sửa nhận biết phòng trống"]:::dung
  v15d["<b>v15d</b> · T5 · Tự học hệ số nhiệt<br/>0.00946"]:::loai
  T7["<b>T7</b> · Nồi hơi và bình nước nóng"]:::dung
  v21["<b>v21</b> · T8 · Xả gió dài sau cuối tuần"]:::san_sang
  T9["<b>T9</b> · Chọn mức trữ lạnh mỗi đêm"]:::dung
  T6["<b>T6</b> · CMA-ES lượt 3"]:::moc
  v23c["<b>v23c</b> · Bộ g01-02 của T6<br/>0.00936"]:::moc
  T10["<b>T10</b> · Dò riêng bộ ấm và bộ lạnh"]:::moc
  T11["<b>T11</b> · Đo trần tính trước 1–3 giờ"]:::thieu
  v6_t11["<b>v6_t11</b> · v6 + T11 1,5 K"]:::dung
  v23c_t11["<b>v23c_t11</b> · v23c + T11 1,5 K<br/>0.00934"]:::nen
  v23d["<b>v23d</b> · H2 · v23c ấm và T10 lạnh<br/>PENDING"]:::cho_diem
  v23d_t11["<b>v23d_t11</b> · v23d + T11 1,5 K<br/>PENDING"]:::thieu_diem
  t12_p1["<b>t12_p1</b> · T12 · Dự phòng hồi nhiệt"]:::dung
  v23c_t13_n2["<b>v23c_t13_n2</b> · T13 · N2 theo phòng<br/>0.00937"]:::dung
  v23c_A["<b>v23c_A</b> · A · Làm mát sớm<br/>PENDING"]:::cho_diem
  v23c_D1["<b>v23c_D1</b> · D1 · Biên theo giờ<br/>PENDING"]:::cho_diem
  early15["<b>early15</b> · Early15 · T14.1<br/>PENDING"]:::cho_diem
  T14["<b>T14</b> · T14 · Lịch khởi động"]:::dung
  T15["<b>T15</b> · T15 · Kiểm tra can thiệp"]:::dung
  S21["<b>S21</b> · S21 · Dò mô phỏng"]:::dung
  S22["<b>S22</b> · S22 · Dò mô phỏng<br/>0.00937"]:::moc
  S23["<b>S23</b> · S23 · Dò mô phỏng"]:::dung
  S23b["<b>S23b</b> · S23b · Dò mô phỏng<br/>0.00938"]:::moc
  S24["<b>S24</b> · S24 · Dò mô phỏng<br/>0.00937"]:::moc
  v0 --> v1
  v1 --> v2
  v2 --> v3
  v3 --> v4
  v3 --> v6
  v3 --> v6ML
  v3 --> v8
  v3 --> v9
  v4 --> v7
  v6 -->|Làm mát sớm| v7
  v6 --> v10
  v8 -->|Nước nóng| v10
  v6 --> T1
  v6 --> v12
  v6 --> T3
  v6 --> T4
  v6 --> v15d
  v6 --> T7
  v6 --> v21
  v6 --> T9
  v6 --> T6
  T6 --> v23c
  v6 --> T10
  v23c -->|Mốc g01-02| T10
  v6 --> T11
  v6 --> v6_t11
  v23c --> v23c_t11
  v6_t11 -->|Lớp nới 1,5 K| v23c_t11
  T10 --> v23d
  v23c -->|Bộ ấm| v23d
  v23d --> v23d_t11
  v6_t11 -->|Lớp nới 1,5 K| v23d_t11
  v23c --> t12_p1
  v23c --> v23c_t13_n2
  T9 -->|Bộ lập kế hoạch| v23c_t13_n2
  v23c --> v23c_A
  v23c --> v23c_D1
  v23c --> early15
  v23c --> T14
  v12 --> S21
  S21 --> S22
  S22 --> S23
  S22 --> S23b
  S22 --> S24
  classDef nen fill:#1a7f37,color:#fff,stroke:#116329
  classDef moc fill:#ddf4ff,color:#0a3069,stroke:#54aeff
  classDef hoa fill:#eaeef2,color:#24292f,stroke:#8c959f
  classDef loai fill:#ffebe9,color:#82071e,stroke:#ff8182
  classDef dung fill:#fff,color:#57606a,stroke:#8c959f,stroke-dasharray:4 3
  classDef san_sang fill:#dafbe1,color:#116329,stroke:#4ac26b
  classDef cho_diem fill:#fff8c5,color:#633c01,stroke:#d4a72c
  classDef thieu_diem fill:#fff1e5,color:#762c00,stroke:#fb8f44
  classDef thieu fill:#fff1e5,color:#762c00,stroke:#fb8f44
  classDef dang_chay fill:#fff1e5,color:#762c00,stroke:#fb8f44
  classDef loi fill:#ffebe9,color:#82071e,stroke:#cf222e,stroke-width:3px
```

Chú giải · **xanh đậm** (bản chính) · **xanh dương nhạt** (mốc cũ) · **xám** (hòa) · **đỏ nhạt** (loại hoặc lỗi) · **trắng viền đứt** (dừng) · **xanh lá nhạt** (sẵn sàng nộp) · **vàng** (chờ điểm) · **cam** (chưa có kết quả hoặc đang chạy)

## Các mốc giảm điểm Kaggle trong sổ

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#1f6feb"}}}}%%
xychart-beta
  x-axis ["HL", "v0", "v3", "v6", "v12", "v23c", "v23c_t11"]
  y-axis "Điểm Kaggle × 1000" 9.2 --> 10.1
  line [10.01, 9.53, 9.44, 9.41, 9.40, 9.36, 9.34]
```

Các mốc theo thứ tự trình bày, chỉ lấy điểm công khai đã xác nhận. Trục dọc không bắt đầu từ 0.

## Kết quả theo nhóm ý tưởng

### Nền HBD

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **HL** · Hot Loop | Bộ điều khiển công khai dùng làm đối chứng đầu | — | — | 0.01001 | 59258398 | Mốc cũ | Mốc so sánh ban đầu | [Báo cáo](experiments/kaggle-results.md) |
| **v0** · HBD nguyên bản | Cân bằng nhiệt từng phòng, chọn điểm chạy AHU rẻ nhất | — | Dev +0.275% so với ColdTank | 0.00953 | — | Mốc cũ | Đổi sang HBD làm nền chung | [Báo cáo](../reports/versions/v0.md) |
| **v1** · Tách mô-đun | Tách trách nhiệm từng bước | v0 | Dev +0.000% so với v0 | 0.00953 (kế thừa) | — | Mốc cũ | Khớp lệnh v0, kế thừa điểm | [Báo cáo](../reports/versions/v1.md) |
| **v2** · Chốt khi quá nóng | Thử áp suất cao hơn | v1 | Dev −0.185% so với v1 | — | — | Mốc cũ | Dùng làm nền cho CMA-ES | [Báo cáo](../reports/versions/v2.md) |
| **v3** · Tối ưu CMA-ES | Dò tự động 15 tham số, thêm chốt áp suất khi nóng | v2 | Dev −1.594% so với v2 | 0.00944 | 59547308, 59547304 | Mốc cũ | Dò tham số có ích, dùng làm nền đến v6 | [Báo cáo](../reports/versions/v3.md) |

### Lịch chạy

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **v4** · Tắt AHU cuối ca | Tắt AHU ở bước cuối của ca | v3 | Dev −0.128% so với v3 | 0.00953 | 59611528 | Loại | Local giảm nhưng Kaggle tăng | [Báo cáo](../reports/versions/v4.md) |
| **v7** · Ghép v4 với v6 | Tắt cuối ca và xả gió sớm | v4 | Dev −1.939% so với v4 | 0.00950 | — | Loại | Lớp tắt cuối ca làm xấu điểm Kaggle | [Báo cáo](../reports/versions/v7.md) |
| **T1** · Sưởi theo nhịp | Sưởi một nhịp rồi tắt AHU để tòa tự trôi | v6 | Kích hoạt 0 lần trong 576 bước | — | — | Dừng | Không kích hoạt nên điểm không đổi, đã loại | [Báo cáo](../reports/tracks/t1.md) |
| **v12** · T2 · Khởi động từng AHU | Mỗi AHU tự tính giờ khởi động | v6 | — | 0.00940 | — | Hòa | Trong dải hòa so với v6 | [Báo cáo](../reports/tracks/t2.md) |
| **T3** · Hạ sàn nhiệt đêm | Cho phòng lạnh hơn khi tòa trống | v6 | Trần tiết kiệm 0% | — | — | Dừng | Không còn gì để tiết kiệm | [Báo cáo](../reports/tracks/t3.md) |
| **T11** · Đo trần tính trước 1–3 giờ | Thử cách khác từ cùng trạng thái, theo dõi tới sáng hôm sau | v6 | — | — | — | Chưa có kết quả | Đã có gói đo. Chưa tìm thấy kết quả chốt | [Báo cáo](../reports/tracks/t11.md) |
| **v6_t11** · v6 + T11 1,5 K | Nới biên nóng 0,5–1,5 K ở phòng được nhận biết là trống | v6 | Hồi phục · 8 ca × 10 ngày, −0.096% so với v6 | — | — | Dừng | Dừng thử trên v6 sau 10 ngày. Dùng lại lớp nới trên hai nền khác | [Báo cáo](../reports/tracks/t11_recovery.md) |
| **v23c_t11** · v23c + T11 1,5 K | Nới biên nóng ở phòng trống trên nền g01-02 | v23c | — | 0.00934 | 59840485 | Bản chính | Được chọn theo điểm công khai | [Báo cáo](../reports/refactor/dot1.md) |
| **v23d_t11** · v23d + T11 1,5 K | Thêm lớp nới biên nóng vào H2 | v23d | K2 · 11 ca × 7 ngày, 0.01021239, −1.184% so với v6, −0.203% so với H2, đạt 5/5 | PENDING · chưa rõ mã bài | — | Chưa có điểm công khai | Đo riêng lợi ích của T11 trên H2 | [Báo cáo](../reports/tracks/t10_k2p2t11.md) |
| **T14** · T14 · Lịch khởi động | Chọn giờ theo trạng thái đầu ngày | v23c | T14.2, tuần 2 giảm chi phí 0,2763% | — | — | Dừng | Chưa triển khai học lịch toàn tòa | [Báo cáo](../reports/tracks/t14_2.md) |

### Trữ lạnh

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **v6** · Xả gió mát trước giờ làm | Dùng gió ngoài mát làm nguội tòa trước 06:00 | v3 | Dev −1.804% so với v4 | 0.00941 | 59612289 | Mốc cũ | Nền của T6 và T10 | [Báo cáo](experiments/preflush.md) |
| **v6ML** · Học thời điểm xả gió | Mô hình R0 chọn lúc xả gió | v3 | Pilot Denver −2,13% | 0.00941 | 59612270 | Hòa | Bằng quy tắc v6 | [Báo cáo](experiments/preflush.md) |
| **v21** · T8 · Xả gió dài sau cuối tuần | Mở cửa sổ xả gió tối đa 11 giờ | v6 | Xác nhận 3 ca −0,181% | Chưa nộp | — | Sẵn sàng nộp | Lợi chỉ ở Denver 6, để dành ghép vào bản thắng | [Báo cáo](../reports/tracks/t8.md) |
| **T9** · Chọn mức trữ lạnh mỗi đêm | Mỗi đêm so các mức trữ lạnh rồi chọn | v6 | Trần −0,784%, kiểm tra chéo theo tòa +0,156% | — | — | Dừng | Có lợi nếu biết trước nhưng không đoán được đêm nào | [Báo cáo](../reports/tracks/t9.md) |
| **v23c_t13_n2** · T13 · N2 theo phòng | Chỉ trữ lạnh cho phòng được chọn | v23c | — | 0.00937 | 59833911 | Dừng | Dừng sau K1. Không đạt mục tiêu giảm 2% | [Báo cáo](../reports/tracks/t13.md) |

### Thiết bị

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **v8** · Nước nóng theo tải coil | Đặt nước nóng vừa đủ cho tải sưởi | v3 | Pilot −0.118% so với v3 | 0.00944 | 59613608 | Hòa | Bằng v3 | [Báo cáo](experiments/coil-hot-water.md) |
| **v9** · Áp suất quạt trung gian | Thêm mức áp suất quạt ở giữa | v3 | Pilot −0.035% so với v3 | 0.00943 | 59625098 | Hòa | Gần bằng v3 | [Báo cáo](experiments/fan-pressure.md) |
| **v10** · Ghép v8 với v6 | Xả gió sớm và nước nóng theo tải | v6 | Pilot 2 ca −0,057% | 0.00941 | 59626850 | Hòa | Bằng v6 | [Báo cáo](experiments/preflush-coil-hot-water.md) |
| **T7** · Nồi hơi và bình nước nóng | Giảm thất thoát của bình | v6 | Trần tiết kiệm 0,463% | — | — | Dừng | Trần dưới ngưỡng 0,5% | [Báo cáo](../reports/tracks/t7.md) |

### Mô hình

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **T4** · Sửa nhận biết phòng trống | Sửa lỗi khóa bộ nhận biết | v6 | Trần tiết kiệm 0% trên mẫu đã đọc | — | — | Dừng | Không thấy lỗi trên mẫu đã đọc | [Báo cáo](../reports/tracks/t4.md) |
| **v15d** · T5 · Tự học hệ số nhiệt | RLS với prior từ hình học tòa | v6 | — | 0.00946 | — | Loại | Kém v6 trên Kaggle | [Báo cáo](../reports/tracks/t5.md) |

### Dò tham số

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **T6** · CMA-ES lượt 3 | Dò 8 tham số trên 10 kịch bản, 2 seed | v6 | — | — | — | Mốc cũ | Dừng sau 166/180 lượt, dùng g01-02 cho v23c | [Báo cáo](../reports/tracks/t6.md) |
| **v23c** · Bộ g01-02 của T6 | Thay 8 hằng số của v6 | T6 | Train có trọng số −0.754% so với v20 · Dev 0.009040629 (mốc) | 0.00936 | — | Mốc cũ | Bộ ấm của H2 và nền của T11. Vượt ngưỡng tiện nghi 4/20 lượt train | [Báo cáo](../reports/tracks/t6.md) |
| **T10** · Dò riêng bộ ấm và bộ lạnh | CMA-ES song song, mỗi nhóm thời tiết 9 tham số | v6 | — | — | — | Mốc cũ | Chỉ bộ lạnh từ T10 đi vào H2 | [Báo cáo](../reports/tracks/t10.md) |
| **v23d** · H2 · v23c ấm và T10 lạnh | Đổi bộ quanh −5 °C, vùng trễ 4 K | T10 | K2 · 11 ca × 7 ngày, 0.01023318, −0.983% so với v6, đạt 5/5 | PENDING | 59853340 | Chờ điểm Kaggle | Bộ lạnh T10 và bộ ấm g01-02. Tệp nộp chưa xác định | [Báo cáo](../reports/tracks/t10_k2p2.md) |

### Hồi nhiệt

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **t12_p1** · T12 · Dự phòng hồi nhiệt | Dùng lịch sử phòng để chờ tối đa hai bước | v23c | Pilot +0.034% so với v23c | — | — | Dừng | Không cải thiện điểm gộp | [Báo cáo](../reports/tracks/t12.md) |

### Các nhánh v23c

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **v23c_A** · A · Làm mát sớm | Thích ứng với tốc độ hạ nhiệt | v23c | Train −0.046% so với v23c · Dev −1.388% so với v23c | PENDING | 59854779 | Chờ điểm Kaggle | Dẫn đầu dev_14, một ca vượt ngưỡng tiện nghi | [Báo cáo](../reports/v23c/README.md) |
| **v23c_D1** · D1 · Biên theo giờ | Đổi biên làm mát theo giờ | v23c | Train −0.062% so với v23c · Dev −0.066% so với v23c | PENDING | 59847507 | Chờ điểm Kaggle | Qua ngưỡng tiện nghi trên 14 ca dev | [Báo cáo](../reports/v23c/README.md) |
| **early15** · Early15 · T14.1 | Khởi động sớm 15 phút | v23c | Train −0.021% so với v23c | PENDING | 59849789 | Chờ điểm Kaggle | Đo riêng với phiên học lịch T14.2 | [Báo cáo](../reports/tracks/t14_1.md) |

### Chẩn đoán

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **T15** · T15 · Kiểm tra can thiệp | Tách từng can thiệp trên đối chứng lịch sử | — | M1 +2,687%, M3 +1,060% | — | — | Dừng | Chỉ M2 qua ngưỡng xin duyệt tiếp. O dùng nhãn tương lai | [Báo cáo](../reports/tracks/t15.md) |

### Dò mô phỏng

| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|---|
| **S21** · S21 · Dò mô phỏng | Lưới áp suất và chi phí theo giờ | v12 | −0,065% so với v12, 6 ca | Chưa nộp | — | Dừng | Dòng dò mô phỏng riêng | [Báo cáo](experiments/kaggle-results.md) |
| **S22** · S22 · Dò mô phỏng | BASE_MARGIN 0.02, MARGIN_SIGMA 1.2 | S21 | −0,42% so với S21, 8 ca | 0.00937 | — | Mốc cũ | Dòng dò mô phỏng riêng | [Báo cáo](experiments/kaggle-results.md) |
| **S23** · S23 · Dò mô phỏng | LEAD_HOURS_PER_K 0.065 | S22 | −1,11% so với S22, 14 ca | Chưa nộp | — | Dừng | Dòng dò mô phỏng riêng | [Báo cáo](experiments/kaggle-results.md) |
| **S23b** · S23b · Dò mô phỏng | LEAD_HOURS_PER_K 0.045 | S22 | −1,57% so với S22, 14 ca | 0.00938 | — | Mốc cũ | Dòng dò mô phỏng riêng | [Báo cáo](experiments/kaggle-results.md) |
| **S24** · S24 · Dò mô phỏng | LEAD_HOURS_PER_K 0.03 | S22 | −1,78% so với S22, 14 ca | 0.00937 | — | Mốc cũ | Dòng dò mô phỏng riêng | [Báo cáo](experiments/kaggle-results.md) |

Chỉ so kết quả nội bộ trên cùng tập chấm và cùng đối chứng. Nhánh gốc thể hiện quan hệ phát triển. Bản đối chứng của phép đo có thể khác nhánh gốc.

## Khi có kết quả mới

1. Cập nhật điểm trong [sổ phiên bản](../hvac/versions.json). Dùng mã phiên bản cho trường Kaggle trong [flow.json](experiments/flow.json).
2. Đặt `main_policy` trong sổ. Sơ đồ tự đánh dấu bản chính và các bài chờ điểm.
3. Chạy `python -m tools.update_versions` rồi `python -m tools.update_versions --check`.

`trang_thai` dùng các giá trị `moc` (mốc cũ), `hoa` (hòa), `loai` (loại), `dung` (dừng), `san_sang` (sẵn sàng nộp), `thieu` (chưa có kết quả), `dang_chay` (đang chạy).
