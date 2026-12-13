# Luồng thử nghiệm và kết quả

<!-- Sinh tự động bằng python tools/build_flow.py. Sửa docs/experiments/flow.json, không sửa tệp này. -->

Cập nhật 13/12/2026. Điểm Kaggle càng thấp càng tốt.

## Tóm tắt

- **Nền hiện tại:** v23a · A · Hai bộ ấm và lạnh, Kaggle **0.00931**.
- **Tiến bộ:** −7,0% so với Hot Loop (0.01001).
- **Khối lượng:** 25 thử nghiệm, gồm 15 đã kết luận hòa, loại hoặc dừng, 5 còn mở.

## Một ý tưởng đi qua những bước nào

```mermaid
flowchart LR
  A["Ý tưởng"] --> B["Đo trần tiết kiệm<br/>từ log có sẵn"]
  B -->|"Trần quá nhỏ"| X["Dừng, ghi lý do"]
  B -->|"Đáng thử"| C["So từng cặp với nền<br/>cùng kịch bản, cùng seed"]
  C -->|"Không có lợi"| X
  C -->|"Có lợi"| D["Đóng gói notebook<br/>đối chiếu lệnh"]
  D --> E["Nộp Kaggle"]
  E -->|"≤ 0.00929"| F["Làm nền mới"]
  E -->|"Ở giữa"| G["Hòa, giữ để ghép"]
  E -->|"≥ 0.00933"| H["Loại, ghi lý do"]
```

Ngưỡng tính từ nền v23a: chênh 0.00001 coi như hòa.

## Các bản phát triển từ đâu

Mũi tên đi từ bản cha sang bản thử. Số dưới tên là điểm Kaggle.

```mermaid
flowchart LR
  HL["<b>HL</b> · Hot Loop<br/>0.01001"]:::moc
  v0["<b>v0</b> · HBD nguyên bản<br/>0.00953"]:::moc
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
  T6["<b>T6</b> · CMA-ES lượt 3"]:::dang_chay
  v23c["<b>v23c</b> · C · Bộ g01-02 của T6<br/>0.00936"]:::hoa
  v23b["<b>v23b</b> · B · Chỉ nhóm khối nhiệt<br/>0.00939"]:::hoa
  v23a["<b>v23a</b> · A · Hai bộ ấm và lạnh<br/>0.00931"]:::nen
  T10["<b>T10</b> · Dò riêng bộ ấm và bộ lạnh"]:::dang_chay
  T11["<b>T11</b> · Đo trần tính trước 1–3 giờ"]:::dang_chay
  T11b["<b>T11b</b> · Nới phòng trống buổi chiều"]:::dang_chay
  v0 --> v3
  v3 --> v4
  v3 --> v6
  v3 --> v6ML
  v3 --> v8
  v3 --> v9
  v6 --> v7
  v6 --> v10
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
  v6 --> v23b
  v6 --> v23a
  v23a --> T10
  v6 --> T11
  v6 --> T11b
  classDef nen fill:#1a7f37,color:#fff,stroke:#116329
  classDef moc fill:#ddf4ff,color:#0a3069,stroke:#54aeff
  classDef hoa fill:#eaeef2,color:#24292f,stroke:#8c959f
  classDef loai fill:#ffebe9,color:#82071e,stroke:#ff8182
  classDef dung fill:#fff,color:#57606a,stroke:#8c959f,stroke-dasharray:4 3
  classDef san_sang fill:#dafbe1,color:#116329,stroke:#4ac26b
  classDef cho_diem fill:#fff8c5,color:#633c01,stroke:#d4a72c
  classDef dang_chay fill:#fff1e5,color:#762c00,stroke:#fb8f44
  classDef loi fill:#ffebe9,color:#82071e,stroke:#cf222e,stroke-width:3px
```

Màu: **xanh đậm** (nền) · **xanh dương nhạt** (mốc cũ) · **xám** (hòa) · **đỏ nhạt** (loại hoặc lỗi) · **trắng viền đứt** (dừng) · **xanh lá nhạt** (sẵn sàng nộp) · **vàng** (chờ điểm) · **cam** (đang chạy)

## Điểm Kaggle tốt nhất qua từng bước

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#1f6feb"}}}}%%
xychart-beta
  x-axis ["HL", "v0", "v3", "v6", "v12", "v23c", "v23a"]
  y-axis "Điểm Kaggle × 1000" 9.2 --> 10.1
  line [10.01, 9.53, 9.44, 9.41, 9.40, 9.36, 9.31]
```

Trục dọc không bắt đầu từ 0.

## Kết quả theo nhóm ý tưởng

### Nền HBD

| Bản | Ý tưởng | So với | Kết quả local | Kaggle | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|
| **HL** · Hot Loop | Bộ điều khiển công khai dùng làm đối chứng đầu | — | — | 0.01001 | Mốc cũ | Mốc so sánh ban đầu | [Báo cáo](experiments/kaggle-results.md) |
| **v0** · HBD nguyên bản | Cân bằng nhiệt từng phòng, chọn điểm chạy AHU rẻ nhất | — | Dev 14 cặp +0,275% so với ColdTank | 0.00953 | Mốc cũ | Đổi sang HBD làm nền chung | [Báo cáo](../reports/versions/v0.md) |
| **v3** · Tối ưu CMA-ES | Dò tự động 15 tham số, thêm chốt áp suất khi nóng | v0 | Dev 14 cặp −1,594% | 0.00944 | Mốc cũ | Dò tham số có ích, dùng làm nền đến v6 | [Báo cáo](../reports/versions/v3.md) |

### Lịch chạy

| Bản | Ý tưởng | So với | Kết quả local | Kaggle | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|
| **v4** · Tắt AHU cuối ca | Tắt AHU ở bước cuối của ca | v3 | Dev 14 cặp −0,128% | 0.00953 | Loại | Local giảm nhưng Kaggle tăng | [Báo cáo](../reports/versions/v4.md) |
| **v7** · Ghép v4 với v6 | Tắt cuối ca và xả gió sớm | v6 | Dev 14 cặp −1,939% so với v4 | 0.00950 | Loại | Lớp tắt cuối ca làm xấu điểm Kaggle | [Báo cáo](../reports/versions/v7.md) |
| **T1** · Sưởi theo nhịp | Sưởi một nhịp rồi tắt AHU để tòa tự trôi | v6 | Kích hoạt 0 lần trong 576 bước | — | Dừng trước khi nộp | Không kích hoạt nên điểm không đổi, đã loại | [Báo cáo](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/track/t1/reports/tracks/t1.md) |
| **v12** · T2 · Khởi động từng AHU | Mỗi AHU tự tính giờ khởi động | v6 | — | 0.00940 | Hòa | Chênh 0.00001, coi như hòa | [Báo cáo](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/track/t2/reports/tracks/t2.md) |
| **T3** · Hạ sàn nhiệt đêm | Cho phòng lạnh hơn khi tòa trống | v6 | Trần tiết kiệm 0% | — | Dừng trước khi nộp | Không còn gì để tiết kiệm | [Báo cáo](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/track/t3/reports/tracks/t3.md) |
| **T11** · Đo trần tính trước 1–3 giờ | Thử cách khác từ cùng trạng thái, theo dõi tới sáng hôm sau | v6 | — | — | Đang chạy | Đã đóng gói, chưa có kết quả | — |
| **T11b** · Nới phòng trống buổi chiều | Nới biên nóng 0,5–1,5 K ở phòng được nhận biết là trống | v6 | 8 ca, mức 1,5 K −0,296% | — | Đang chạy | Đang thử mức 1,5 K trên seed mới | — |

### Trữ lạnh

| Bản | Ý tưởng | So với | Kết quả local | Kaggle | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|
| **v6** · Xả gió mát trước giờ làm | Dùng gió ngoài mát làm nguội tòa trước 06:00 | v3 | Dev 14 cặp −1,804% | 0.00941 | Mốc cũ | Nền của các thử nghiệm tới ngày 13/12, v23a đã vượt | [Báo cáo](experiments/preflush.md) |
| **v6ML** · Học thời điểm xả gió | Mô hình R0 chọn lúc xả gió | v3 | Pilot Denver −2,13% | 0.00941 | Hòa | Bằng quy tắc v6 | [Báo cáo](experiments/preflush.md) |
| **v21** · T8 · Xả gió dài sau cuối tuần | Mở cửa sổ xả gió tối đa 11 giờ | v6 | Xác nhận 3 ca −0,181% | — | Sẵn sàng nộp | Lợi chỉ ở Denver 6, để dành ghép vào bản thắng | — |
| **T9** · Chọn mức trữ lạnh mỗi đêm | Mỗi đêm so các mức trữ lạnh rồi chọn | v6 | Trần −0,784%, kiểm tra chéo theo tòa +0,156% | — | Dừng trước khi nộp | Có lợi nếu biết trước nhưng không đoán được đêm nào | [Báo cáo](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/track/t9/reports/tracks/t9.md) |

### Thiết bị

| Bản | Ý tưởng | So với | Kết quả local | Kaggle | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|
| **v8** · Nước nóng theo tải coil | Đặt nước nóng vừa đủ cho tải sưởi | v3 | Pilot 2 ca −0,118% | 0.00944 | Hòa | Bằng v3 | [Báo cáo](experiments/coil-hot-water.md) |
| **v9** · Áp suất quạt trung gian | Thêm mức áp suất quạt ở giữa | v3 | Pilot 3 ca −0,0353% | 0.00943 | Hòa | Gần bằng v3 | [Báo cáo](experiments/fan-pressure.md) |
| **v10** · Ghép v8 với v6 | Xả gió sớm và nước nóng theo tải | v6 | Pilot 2 ca −0,057% | 0.00941 | Hòa | Bằng v6 | [Báo cáo](experiments/preflush-coil-hot-water.md) |
| **T7** · Nồi hơi và bình nước nóng | Giảm thất thoát của bình | v6 | Trần tiết kiệm 0,463% | — | Dừng trước khi nộp | Trần dưới ngưỡng 0,5% | [Báo cáo](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/track/t7/reports/tracks/t7.md) |

### Mô hình

| Bản | Ý tưởng | So với | Kết quả local | Kaggle | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|
| **T4** · Sửa nhận biết phòng trống | Sửa lỗi khóa bộ nhận biết | v6 | Trần tiết kiệm 0% trên mẫu đã đọc | — | Dừng trước khi nộp | Không thấy lỗi trên mẫu đã đọc | [Báo cáo](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/track/t4/reports/tracks/t4.md) |
| **v15d** · T5 · Tự học hệ số nhiệt | RLS với prior từ hình học tòa | v6 | — | 0.00946 | Loại | Kém nền 0.00005 | [Báo cáo](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/track/t5/reports/tracks/t5.md) |

### Dò tham số

| Bản | Ý tưởng | So với | Kết quả local | Kaggle | Trạng thái | Kết luận | Nguồn |
|---|---|---|---|---:|---|---|---|
| **T6** · CMA-ES lượt 3 | Dò 8 tham số trên 10 kịch bản, 2 seed | v6 | 3/8 ứng viên đã chấm xong | — | Đang chạy | Đã có ứng viên g01-02 | [Báo cáo](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/track/t6/reports/tracks/t6.md) |
| **v23c** · C · Bộ g01-02 của T6 | Thay 8 hằng số của v6 | T6 | Train 20 lượt −0,754% có trọng số, tốt hơn 20/20 | 0.00936 | Hòa | Giảm 0.00005 so với v6, kém A 0.00005 | — |
| **v23b** · B · Chỉ nhóm khối nhiệt | 5 hằng số khối nhiệt và nới nhiệt độ của une-vie | v6 | — | 0.00939 | Hòa | Giảm 0.00002, đã nằm trong A. Version 1 lỗi phía Kaggle | — |
| **v23a** · A · Hai bộ ấm và lạnh | 23 hằng số của une-vie, đổi bộ quanh −16 °C | v6 | — | 0.00931 | Nền hiện tại | Giảm 0.00010 so với v6, làm nền mới | — |
| **T10** · Dò riêng bộ ấm và bộ lạnh | CMA-ES song song, mỗi nhóm thời tiết 9 tham số | v23a | — | — | Đang chạy | Gói đầu dùng nền v6, cần đóng gói lại trên v23a | [Báo cáo](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/track/t10/reports/tracks/t10.md) |

Các số local dùng tập chấm khác nhau nên chỉ so trong cùng một dòng, giữa bản thử và bản cha.

## Khi có kết quả mới

1. Sửa dòng tương ứng trong [flow.json](experiments/flow.json): `kaggle`, `trang_thai`, `ket_luan` và `cap_nhat`.
2. Nếu có nền mới, đổi nền cũ sang `moc` và bản thắng sang `nen`.
3. Chạy `python tools/build_flow.py`, rồi commit cả hai tệp.

`trang_thai` nhận: `nen` (nền hiện tại), `moc` (mốc cũ), `hoa` (hòa), `loai` (loại), `dung` (dừng trước khi nộp), `san_sang` (sẵn sàng nộp), `cho_diem` (chờ điểm kaggle), `dang_chay` (đang chạy), `loi` (lỗi khi nộp).
