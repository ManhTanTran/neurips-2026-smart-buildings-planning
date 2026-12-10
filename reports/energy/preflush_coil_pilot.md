# Pilot v3 CMA ghép làm mát trước giờ và nước nóng theo tải coil

**Pilot trượt tiêu chí hồi phục.** Ở cuối cửa sổ hồi phục tối đa, PW có điểm đã bù nhiệt bồn thấp hơn P 0,057% và W 0,225%. Pilot trượt vì bồn Phoenix 8 vẫn chênh 6,156 K, vượt ngưỡng 0,10 K.

## Cấu hình đã khóa

- A dùng `energy-hbd-cma.ipynb`, có điểm Kaggle **0.00944**. P dùng quy tắc B của bài **#59612289**, Version 2. W dùng 4C của bài **#59613608**, Version 1. Hai điểm B/C đang chờ khi khóa. B đơn giản hơn và giảm điểm Denver 2,41% so với 2,13% của C trong pilot trước. [Pilot làm mát](../../docs/experiments/preflush.md) · [Pilot nước nóng](coil_hot_water_pilot.md) · [P phiên bản đã nộp](https://www.kaggle.com/code/tantranmanh/smart-buildings-v6-rule?scriptVersionId=380435058) · [W phiên bản đã nộp](https://www.kaggle.com/code/tantranmanh/smart-buildings-v8-coil-hot-water?scriptVersionId=380447600)
- Đã tải đúng phiên bản P và W từ Kaggle và đối chiếu từng ô với hiện vật cục bộ. Manifest ghi SHA-256 của các notebook, mã tổ hợp PW, trình chạy và dữ liệu ca. [Manifest khóa trước](../../experiments/energy/preflush-coil/manifest.json)
- Mỗi nhánh chạy quỹ đạo riêng trên cửa sổ chung 2.016 bước 5 phút, seed người 72001 và seed toàn cục 1701. Hai cơ chế tắt sau 732 bước. Checksum khởi tạo và chuỗi số người từng phòng khớp trong từng ca.
- Chi phí bằng âm của reward simulator với trọng số tiện nghi 0,6, năng lượng 0,2 và carbon 0,2. Điểm thấp hơn là tốt hơn. Tiện nghi trong giờ tính cả hồi phục. Các mốc giờ theo đồng hồ simulator.
- Thiếu hụt nhiệt cuối kỳ được định giá theo nhiệt dung bồn và giá năng lượng, carbon của bước cuối. Mốc chung trong từng ca là bồn nóng nhất ở cuối cửa sổ. [Số đo và checksum trace](../../experiments/energy/preflush-coil/results.json)

## Điểm cuối cửa sổ hồi phục

| Ca | A | P | W | PW | ΔPW−P | ΔPW−W | ΔPW−A | I |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| building_train_4/phoenix_8 | 0,003019275 | 0,002993269 | 0,003012769 | 0,002986705 | -0,000006564 | -0,000026064 | -0,000032570 | -0,000000058 |
| building_train_8/phoenix_4 | 0,008578281 | 0,008578281 | 0,008578281 | 0,008578281 | +0,000000000 | +0,000000000 | +0,000000000 | +0,000000000 |
| **Trung bình ghép cặp** | 0,005798778 | 0,005785775 | 0,005795525 | 0,005782493 | -0,000003282 | -0,000013032 | -0,000016285 | -0,000000029 |

Bảng dùng điểm trung bình mỗi bước đã bù nhiệt bồn. I = PW − P − W + A.

| Ca, điểm đo | ΔPW−P | ΔPW−W | ΔPW−A | I |
|---|---:|---:|---:|---:|
| building_train_4/phoenix_8 | -0,000018408 | -0,000026182 | -0,000044413 | -0,000000176 |
| building_train_8/phoenix_4 | +0,000000000 | +0,000000000 | +0,000000000 | +0,000000000 |
| **Trung bình ghép cặp** | -0,000009204 | -0,000013091 | -0,000022207 | -0,000000088 |

Chênh nhiệt bồn lớn nhất giữa bốn nhánh tại từng mốc theo dõi là 1.152 bước → 7,9719 K · 1.440 bước → 7,3139 K · 1.728 bước → 6,7102 K · 2.016 bước → 6,1563 K.

## building_train_4/phoenix_8

Dùng hình học và dữ liệu thời tiết của ca train Phoenix 8. Chỉ dời mốc bắt đầu trong bản cấu hình tạm đến Chủ nhật 29/10, trước cửa sổ preflush. Đêm trước thứ Ba 31/10, trung bình ngoài trời 24 giờ tính đến 03:00 là 19,3 °C, rồi sáng xuống 11,2 °C. Trên ca thứ Ba 06:00–19:00, trace P phát lệnh preflush 30 bước trước giờ mở và trace W đổi điểm đặt dưới tải 25 bước trong cùng chu kỳ 02:30–19:00. Ca thứ Hai, P có 0 bước và W có 42 bước dưới tải.

Đo từ 2023-10-29 06:00 đến 2023-11-05 06:00:00. Tắt can thiệp lúc 2023-10-31 19:00.

| Nhánh | P đổi lệnh | W đổi lệnh | W đổi dưới tải | Tiện nghi trong giờ | Quạt kWh | Lạnh kWh | Bơm kWh | Gas kWh | Carbon kg | Tổng điểm đo | Tổng đã bù | Bồn lúc tắt K | Bồn cuối K |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 0 | 0 | 0 | 1,0845e-06 | 197,176 | 1122,069 | 0,000046 | 17,020 | 135,881 | 6,086857 | 6,086857 | 336,918 | 323,799 |
| P | 30 | 0 | 0 | 1,0382e-06 | 199,738 | 1108,384 | 0,000048 | 17,184 | 134,719 | 6,034430 | 6,034430 | 336,918 | 323,799 |
| W | 0 | 143 | 67 | 1,0844e-06 | 197,176 | 1122,069 | 0,000059 | 0,000 | 132,796 | 6,050103 | 6,073742 | 327,969 | 317,704 |
| PW | 30 | 143 | 69 | 1,0378e-06 | 199,738 | 1108,384 | 0,000061 | 0,000 | 131,605 | 5,997320 | 6,021197 | 327,879 | 317,643 |

Gas bù A / P / W / PW bằng 0,0000 / 0,0000 / 10,6157 / 10,7223 kWh. Chênh nhiệt lớn nhất cuối cửa sổ 6,1563 K.

PW lệch -0,219% điểm đã bù và -3,1691e-10 điểm phạt tiện nghi trong giờ mỗi bước so với bản đơn tốt nhất theo từng chỉ số.

| Giai đoạn | Nhánh | Bước | Phạt tiện nghi bình quân | Quạt kWh | Lạnh kWh | Bơm kWh | Gas kWh | Carbon kg | Tổng điểm đo |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Trước ca | A | 84 | 7,4695e-06 | 1,022 | 0,000 | 0,000018 | 9,568 | 1,825 | 0,026071 |
| Trước ca | P | 84 | 7,4695e-06 | 5,982 | 0,000 | 0,000019 | 9,702 | 2,285 | 0,048110 |
| Trước ca | W | 84 | 7,4550e-06 | 1,022 | 0,000 | 0,000022 | 0,000 | 0,090 | 0,005132 |
| Trước ca | PW | 84 | 7,4550e-06 | 5,982 | 0,000 | 0,000024 | 0,000 | 0,526 | 0,026878 |
| Trong ca | A | 312 | 2,0055e-07 | 70,948 | 260,308 | 0,000028 | 7,453 | 35,011 | 1,566467 |
| Trong ca | P | 312 | 2,0239e-07 | 68,651 | 248,439 | 0,000028 | 7,482 | 33,578 | 1,500623 |
| Trong ca | W | 312 | 2,0021e-07 | 70,948 | 260,308 | 0,000037 | 0,000 | 33,660 | 1,550652 |
| Trong ca | PW | 312 | 2,0205e-07 | 68,651 | 248,439 | 0,000037 | 0,000 | 32,222 | 1,484745 |
| Ngoài ca khác | A | 336 | 0,0000e+00 | 0,000 | 0,000 | 0,000000 | 0,000 | 0,000 | 0,000000 |
| Ngoài ca khác | P | 336 | 0,0000e+00 | 0,000 | 0,000 | 0,000000 | 0,000 | 0,000 | 0,000000 |
| Ngoài ca khác | W | 336 | 0,0000e+00 | 0,000 | 0,000 | 0,000000 | 0,000 | 0,000 | 0,000000 |
| Ngoài ca khác | PW | 336 | 0,0000e+00 | 0,000 | 0,000 | 0,000000 | 0,000 | 0,000 | 0,000000 |
| Hồi phục | A | 1284 | 6,1008e-07 | 125,207 | 861,761 | 0,000000 | 0,000 | 99,045 | 4,494319 |
| Hồi phục | P | 1284 | 5,8148e-07 | 125,106 | 859,945 | 0,000000 | 0,000 | 98,857 | 4,485697 |
| Hồi phục | W | 1284 | 6,1012e-07 | 125,207 | 861,761 | 0,000000 | 0,000 | 99,045 | 4,494319 |
| Hồi phục | PW | 1284 | 5,8137e-07 | 125,106 | 859,945 | 0,000000 | 0,000 | 98,857 | 4,485697 |

| Mở ca | PW đổi lệnh P trước ca | PW đổi lệnh W dưới tải trong chu kỳ | Δ coil thực 3 giờ đầu P−A / PW−W, kWh | Δ coil thực cả ca P−A / PW−W, kWh | Bước lệch >1 W trong cả ca P−A / PW−W |
|---|---:|---:|---:|---:|---:|
| 2023-10-30 06:00:00 | 0 | 42 | +0,0000 / +0,0000 | +0,0000 / +0,0000 | 0 / 0 |
| 2023-10-31 06:00:00 | 30 | 27 | +0,0224 / +0,0224 | +0,0295 / +0,0295 | 45 / 45 |

## building_train_8/phoenix_4

Giữ lịch nguyên gốc của ca train nóng Phoenix 4 với ngoài trời 25,0–41,7 °C trong cửa sổ pilot W đã báo cáo. Pilot P không phát lệnh làm mát trước giờ, W không đổi lệnh nước và bơm không chạy. Ca này kiểm tra khả năng giữ hành vi của nền làm mát.

Đo từ 2023-06-04 06:00 đến 2023-06-11 06:00:00. Tắt can thiệp lúc 2023-06-06 19:00.

| Nhánh | P đổi lệnh | W đổi lệnh | W đổi dưới tải | Tiện nghi trong giờ | Quạt kWh | Lạnh kWh | Bơm kWh | Gas kWh | Carbon kg | Tổng điểm đo | Tổng đã bù | Bồn lúc tắt K | Bồn cuối K |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 0 | 0 | 0 | 2,6987e-06 | 97,054 | 1757,080 | 0,000000 | 0,000 | 182,507 | 17,293815 | 17,293815 | 333,675 | 325,138 |
| P | 0 | 0 | 0 | 2,6987e-06 | 97,054 | 1757,080 | 0,000000 | 0,000 | 182,507 | 17,293815 | 17,293815 | 333,675 | 325,138 |
| W | 0 | 0 | 0 | 2,6987e-06 | 97,054 | 1757,080 | 0,000000 | 0,000 | 182,507 | 17,293815 | 17,293815 | 333,675 | 325,138 |
| PW | 0 | 0 | 0 | 2,6987e-06 | 97,054 | 1757,080 | 0,000000 | 0,000 | 182,507 | 17,293815 | 17,293815 | 333,675 | 325,138 |

Gas bù A / P / W / PW bằng 0,0000 / 0,0000 / 0,0000 / 0,0000 kWh. Chênh nhiệt lớn nhất cuối cửa sổ 0,0000 K.

PW lệch +0,000% điểm đã bù và +0,0000e+00 điểm phạt tiện nghi trong giờ mỗi bước so với bản đơn tốt nhất theo từng chỉ số.

| Giai đoạn | Nhánh | Bước | Phạt tiện nghi bình quân | Quạt kWh | Lạnh kWh | Bơm kWh | Gas kWh | Carbon kg | Tổng điểm đo |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Trước ca | A | 84 | 0,0000e+00 | 3,992 | 57,799 | 0,000000 | 0,000 | 5,459 | 0,549649 |
| Trước ca | P | 84 | 0,0000e+00 | 3,992 | 57,799 | 0,000000 | 0,000 | 5,459 | 0,549649 |
| Trước ca | W | 84 | 0,0000e+00 | 3,992 | 57,799 | 0,000000 | 0,000 | 5,459 | 0,549649 |
| Trước ca | PW | 84 | 0,0000e+00 | 3,992 | 57,799 | 0,000000 | 0,000 | 5,459 | 0,549649 |
| Trong ca | A | 312 | 2,2758e-06 | 36,159 | 658,809 | 0,000000 | 0,000 | 68,852 | 6,501852 |
| Trong ca | P | 312 | 2,2758e-06 | 36,159 | 658,809 | 0,000000 | 0,000 | 68,852 | 6,501852 |
| Trong ca | W | 312 | 2,2758e-06 | 36,159 | 658,809 | 0,000000 | 0,000 | 68,852 | 6,501852 |
| Trong ca | PW | 312 | 2,2758e-06 | 36,159 | 658,809 | 0,000000 | 0,000 | 68,852 | 6,501852 |
| Ngoài ca khác | A | 336 | 0,0000e+00 | 0,000 | 0,000 | 0,000000 | 0,000 | 0,000 | 0,000000 |
| Ngoài ca khác | P | 336 | 0,0000e+00 | 0,000 | 0,000 | 0,000000 | 0,000 | 0,000 | 0,000000 |
| Ngoài ca khác | W | 336 | 0,0000e+00 | 0,000 | 0,000 | 0,000000 | 0,000 | 0,000 | 0,000000 |
| Ngoài ca khác | PW | 336 | 0,0000e+00 | 0,000 | 0,000 | 0,000000 | 0,000 | 0,000 | 0,000000 |
| Hồi phục | A | 1284 | 1,0864e-06 | 56,903 | 1040,472 | 0,000000 | 0,000 | 108,195 | 10,242314 |
| Hồi phục | P | 1284 | 1,0864e-06 | 56,903 | 1040,472 | 0,000000 | 0,000 | 108,195 | 10,242314 |
| Hồi phục | W | 1284 | 1,0864e-06 | 56,903 | 1040,472 | 0,000000 | 0,000 | 108,195 | 10,242314 |
| Hồi phục | PW | 1284 | 1,0864e-06 | 56,903 | 1040,472 | 0,000000 | 0,000 | 108,195 | 10,242314 |

| Mở ca | PW đổi lệnh P trước ca | PW đổi lệnh W dưới tải trong chu kỳ | Δ coil thực 3 giờ đầu P−A / PW−W, kWh | Δ coil thực cả ca P−A / PW−W, kWh | Bước lệch >1 W trong cả ca P−A / PW−W |
|---|---:|---:|---:|---:|---:|
| 2023-06-05 06:00:00 | 0 | 0 | +0,0000 / +0,0000 | +0,0000 / +0,0000 | 0 / 0 |
| 2023-06-06 06:00:00 | 0 | 0 | +0,0000 / +0,0000 | +0,0000 / +0,0000 | 0 / 0 |

## Quyết định và kiểm tra lệnh

| Tiêu chí | Kết quả |
|---|---|
| P và W thực sự đổi lệnh trong cùng một chu kỳ | Đạt |
| PW thắng A, P và W theo điểm ghép cặp sau hồi phục | Đạt |
| Tiện nghi trong giờ mỗi ca nằm trong dung sai 1e-9 điểm/bước | Đạt |
| Mỗi ca nằm trong trần +1% so với bản đơn tốt nhất | Đạt |
| Chênh nhiệt bồn cuối kỳ dưới 0,10 K | Trượt |

Trên 16.128 quan sát vòng kín, tắt cả hai khớp A, chỉ P khớp P và chỉ W khớp W từng byte. Replay khớp lệnh đã thực thi và reset tái lập lệnh ở cả bốn nhánh. Trên cùng quan sát, W chỉ đổi điểm đặt nước. Mọi lệnh qua action spec. PW giữ 15 tham số `g04-06` và chốt áp suất Phoenix.

Lượt kéo dài tái lập từng mảng của tám trace trong 1.152 bước đầu.

## Notebook và Kaggle

Chủ dự án yêu cầu nộp nguyên policy PW đã khóa sau khi xem kết quả pilot. Notebook v10 bật cả hai công tắc suốt lượt thi. Trong pilot, cả hai được tắt ở ranh giới hồi phục.

Notebook v10 có SHA-256 `bd26e74f78292708e0f818f25d70ac00ddfae43d4219bb53de20a825bcaa3520`. Lệnh khớp từng byte trên 4.032 quan sát của hai trace PW khi tái lập lịch công tắc pilot. Replay với hai công tắc luôn bật cũng khớp policy PW đã khóa trên cùng 4.032 quan sát. Thời gian suy luận P95 lần lượt là 2,926 ms ở Phoenix 8 và 1,710 ms ở Phoenix 4, gồm kiểm tra action spec. [Notebook v10](../../kaggle_submission/v10_preflush_coil_hot_water.ipynb) · [Kiểm tra notebook](../../experiments/energy/preflush-coil/package_v10.json)

Kaggle Version 1 · bài nộp [#59626850](https://www.kaggle.com/code/tantranmanh/smart-buildings-v10-preflush-coil-hot-water?scriptVersionId=380556444) · điểm công khai **0.00941**. Tiếp nhận lúc 07:29:54 ngày 10/12/2026 (UTC+7).

Điểm công khai của PW bằng P (0.00941) và thấp hơn A và W (cùng 0.00944) theo độ chính xác Kaggle hiển thị.

Gateway Kaggle chạy xong ca công khai Atlanta 2, 8.641 bước trong 784 giây. Mã từng ô và thiết lập CPU ngoại tuyến đã khớp khi tải lại Version 1.

## Tái lập

Dùng môi trường Python của starter-kit đã ghim. Truyền notebook P nguyên bản có SHA-256 đúng manifest. Chạy lệnh đầu cho mỗi ca vào cùng thư mục đích mới rồi tổng hợp.

```powershell
python -X utf8 -m research.energy.run_preflush_coil_pilot --starter <starter-kit> --preflush <v6_rule.ipynb> --case <ca-train> --output <ket-qua>
python -X utf8 -m research.energy.run_preflush_coil_pilot --output <ket-qua>
```

Khi tổng hợp yêu cầu kéo dài, chạy lại mọi ca với `--extended` vào một thư mục đích mới rồi tổng hợp lại.
