# Nhiệt độ gió cấp trung gian sau preflush của v6 Rule

## Đối chứng và thay đổi

A chạy nguyên notebook v6 Rule Version 2, bài #59612289, điểm Kaggle **0.00941**. API Kaggle xác nhận bài đã chấm và script version `380435058`. Tải đúng Version 2 và so từng ô với notebook trong Git. Các ô khớp, cấu hình Kaggle dùng CPU, tắt Internet và gắn dữ liệu cuộc thi. SHA-256 notebook trong Git là `e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b`. SHA-256 tệp tải là `f6c7c7c74ba01387f602e3dbc62d9081b693165bd34c26c189291ee9ef0c3ab0`. [Notebook Kaggle](https://www.kaggle.com/code/tantranmanh/smart-buildings-v6-rule?scriptVersionId=380435058)

B nối các mức 285,75 · 287,25 · 289 · 291 · 293 · 295 · 297 · 299,5 · 303 K vào cuối lưới SAT gốc, theo cách thử trên v3. Giữ thứ tự ưu tiên cũ khi bằng chi phí, toàn bộ lưới áp suất và hồi gió, biểu thức chọn lệnh, ngưỡng tắt AHU và chốt Phoenix của v6. Cửa sổ mỗi AHU bắt đầu từ bước kế sau lệnh gió ngoài đã phát, kết thúc trước 09:00 của cùng ca và dành ưu tiên cho mọi lệnh preflush tiếp theo. Mốc 09:00 lấy từ cách đo ba giờ đầu ca của báo cáo v6. Policy xác nhận lệnh và lịch từ quan sát, metadata công khai và bộ nhớ của chính nó. [Manifest sàng lọc](../../experiments/energy/v6-sat-midpoint/screen-manifest.json) · [Thử nghiệm SAT trên v3](sat_and_cold_stop.md)

## Kiểm tra lệnh trên trace v6 thật

Trace cũ của world model ghi điện lạnh tổng tòa. Lượt này tái lập ba trace A bằng chính notebook v6, seed người 72001, 864 bước mỗi ca trên starter-kit `1fb75606d12e016463fbc63de704967c5b2bf9d5`. Denver 6 và Phoenix 4 lần lượt khớp checksum chuỗi lệnh v6 trước đây `8b76ec66…` và `1694457a…`, đồng thời tái lập điểm `0.00360822386` và `0.00836813224`. [Đối chứng gốc](v6_preflush.md)

A, B và B tắt phát lại cùng quan sát công khai từ bước 0. Mỗi policy cập nhật bộ nhớ bằng lịch sử lệnh của nó. A và B tắt khớp từng byte với lệnh A vòng kín trên cả ba ca. B sau reset tái lập từng byte. So lệnh cuối theo từng AHU, gồm chạy/tắt, SAT, áp suất, hồi gió, damper và van hâm lại. Sau `env.step`, kiểm run/SAT/áp suất/hồi gió trên đúng thiết bị so với lệnh đã giải chuẩn hóa. Đếm tải khi lưu lượng trên 0,001 m³/s và điện lạnh trên 1 W, đo trên đúng AHU của A tại trạng thái dùng để tính reward sau bước. Tổng điện lạnh từng AHU khớp meter reward. Lệnh B trên replay là phản thực tế, nên số đo tải của B lấy từ lượt vòng kín riêng.

| Ca public train | Bước preflush | Bước trong cửa sổ | Bước có tải lạnh | Bước đổi lệnh trong cửa sổ | Bước đổi lệnh dưới tải | Bước đổi SAT dưới tải | Bước chọn trung điểm dưới tải |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tòa 8 · Denver 6 | 81 | 158 | 44 | 67 | 43 | 42 | 25 |
| Tòa 4 · Phoenix 8 | 66 | 83 | 5 | 4 | 1 | 1 | 1 |
| Tòa 8 · Phoenix 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Tổng | 147 | 241 | 49 | 71 | 44 | 43 | 26 |

Bảng trên đếm mỗi bước một lần dù có nhiều AHU. Dưới đây là số lượt theo thiết bị. Phoenix 4 có ba AHU, tất cả đều bằng 0 trong các cột.

| Ca | AHU | Có tải lạnh trong cửa sổ | Đổi lệnh dưới tải | Đổi SAT dưới tải | Chọn trung điểm dưới tải |
|---|---|---:|---:|---:|---:|
| Denver 6 | 1 | 40 | 38 | 38 | 8 |
| Denver 6 | 2 | 42 | 41 | 38 | 11 |
| Denver 6 | 3 | 43 | 34 | 13 | 9 |
| Phoenix 8 | 1 | 1 | 0 | 0 | 0 |
| Phoenix 8 | 2 | 4 | 1 | 1 | 1 |
| Phoenix 8 | 3 | 0 | 0 | 0 | 0 |
| Phoenix 8 | 4 | 3 | 0 | 0 | 0 |
| Phoenix 8 | 5 | 1 | 0 | 0 | 0 |
| Phoenix 8 | 6 | 3 | 0 | 0 | 0 |

| Ca, AHU | Bước và giờ simulator | SAT A → B (K) | Áp suất A → B (Pa) | Hồi gió A → B | Damper lớn nhất A → B | Lưu lượng A (m³/s) | Điện lạnh A (W) |
|---|---|---:|---:|---:|---:|---:|---:|
| Denver 6, AHU 2 | 315 · 14/08 08:15 | 294 → 295 | 200 → 200 | 0% → 0% | 62,07% → 93,92% | 1,322 | 707,00 |
| Denver 6, AHU 1 | 318 · 14/08 08:30 | 294 → 295 | 200 → 200 | 70% → 70% | 34,68% → 52,55% | 0,905 | 805,03 |
| Denver 6, AHU 3 | 578 · 15/08 06:10 | 294 → 294 | 200 → 200 | 0% → 0% | 78,50% → 78,57% | 1,069 | 506,88 |
| Phoenix 8, AHU 2 | 860 · 01/11 05:40 | 292 → 293 | 200 → 260 | 0% → 0% | 89,00% → 97,76% | 1,675 | 866,64 |

Bốn mẫu đều bật AHU và dùng lệnh van hâm lại 0%. Mẫu AHU 3 cho thấy lịch sử lệnh còn có thể đổi damper tại cùng SAT. Mẫu Phoenix 8 chọn mức áp suất 260 Pa đã nằm trong lưới v6. [Kết quả sàng lọc, dấu vết và mẫu lệnh](../../experiments/energy/v6-sat-midpoint/screen-results.json)

## Pilot vòng kín

Khóa ba ca, seed, cách đo và ngưỡng trong commit `9c816df`. Từ bước 864, tắt việc thêm trung điểm trong B để đo phần nhiệt còn lại. Cả hai tiếp tục chạy bộ điều khiển v6 và giữ trạng thái đã tích lũy. Cần 12 bước liên tục với chênh nhiệt phòng tối đa 0,10 K, khối nhiệt tối đa 0,15 K và bồn tối đa 0,10 K ở mọi ca. Tìm một mốc chung sau ít nhất 1.152 bước, hạn 2.016 bước. Chấm âm reward chính thức, tính cả hồi phục. Dung sai phạt tiện nghi trung bình là 1e−9 điểm/bước mỗi ca, áp dụng cả khi có người và trong giờ lịch. Trần hồi quy điểm mỗi ca là 1%. Điểm trung bình ba cặp phải giảm hơn 1e−9 điểm/bước sau hồi phục. [Manifest pilot](../../experiments/energy/v6-sat-midpoint/pilot-manifest.json)

Cả ba cặp đạt hồi phục ở bước **1.152**, gồm 864 bước điều trị và 288 bước hồi phục. Mỗi cặp khớp checksum trạng thái đầu và chuỗi người theo từng phòng. A vòng kín tái lập byte lệnh và quan sát của sàng lọc. B tắt từ reset và B chạy lại sau reset đều qua kiểm tra từng byte. Replay trên chính quan sát vòng kín của B cũng khớp lệnh đã áp dụng. Phoenix 4 có 0 bước preflush và 0 bước khác lệnh trên toàn bộ lượt.

Chênh lệch dưới đây là **B − A**. Số dương ở cột điểm hay phạt tiện nghi biểu thị kết quả xấu hơn. Tổng điểm là tổng chi phí của toàn bộ 1.152 bước.

| Ca | Tổng A | Tổng B | Δ tổng | Δ điểm/bước | Δ phạt có người/bước | Δ phạt trong lịch/bước |
|---|---:|---:|---:|---:|---:|---:|
| Denver 6 | 4,239019792 | 4,239467749 | +4,47957e−4 | +3,88852e−7 | +1,358e−7 | +1,361e−7 |
| Phoenix 8 | 3,275695009 | 3,275688744 | −6,26553e−6 | −5,43883e−9 | +3,003e−10 | +3,010e−10 |
| Phoenix 4 | 10,387902103 | 10,387902103 | 0 | 0 | 0 | 0 |
| Trung bình cặp | 5,967538968 | 5,967686199 | +1,47231e−4 | +1,27804e−7 | +4,537e−8 | +4,547e−8 |

| Ca | Δ điểm năng lượng/bước | Δ điểm carbon/bước | Δ điện lạnh (kWh) | Δ điện quạt (kWh) | Δ carbon (kg) | Δ độ lệch có người (K·người·giờ) |
|---|---:|---:|---:|---:|---:|---:|
| Denver 6 | +2,665e−7 | +6,703e−8 | −0,107272 | +0,146673 | +0,004448 | +2,975e−4 |
| Phoenix 8 | −4,639e−9 | −9,204e−10 | −0,039370 | +0,037663 | −0,000110 | +2,543e−6 |
| Phoenix 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| Trung bình cặp | +8,730e−8 | +2,204e−8 | −0,048881 | +0,061446 | +0,001446 | +1,000e−4 |

Điện bơm và gas có chênh lệch bằng 0 trên cả ba cặp. Ở Denver, điện quạt tăng 0,146673 kWh và điện lạnh giảm 0,107272 kWh. Điểm tích lũy B−A tăng 0,000434362 trong đoạn điều trị và tăng thêm 0,000013595 trong hồi phục. Ở Phoenix 8, lợi thế điểm từ −0,000023838 cuối điều trị thu về −0,000006266 ở mốc chung.

| Ca | Mốc chung theo giờ simulator | Bồn A / B (K) | Bình quân phòng A / B (K) | Chênh phòng lớn nhất (K) | Chênh nút khối nhiệt lớn nhất (K) | Bước B dùng trung điểm dưới tải |
|---|---|---:|---:|---:|---:|---:|
| Denver 6 | 17/08 06:00 | 328,87189 / 328,87189 | 296,392507 / 296,392512 | 0,00003052 | 0,00006104 | 33 |
| Phoenix 8 | 02/11 06:00 | 332,18078 / 332,18078 | 296,759933 / 296,759936 | 0,00003052 | 0,00006104 | 1 |
| Phoenix 4 | 08/06 06:00 | 330,32977 / 330,32977 | 296,871045 / 296,871045 | 0,00000000 | 0,00000000 | 0 |

Chênh nhiệt bồn bằng 0 cả cuối kỳ lẫn trong 12 bước ổn định ở cả ba cặp. Hai cột chênh nhiệt phòng và khối nhiệt cũng là các cực đại của 12 bước cuối. Thử nghiệm đạt xác minh tải lạnh, hồi phục, đối chứng Phoenix 4 và trần tăng điểm 1% từng ca. Bộ kiểm thử HVAC qua **21/21**.

**Dừng trước khi nộp Kaggle.** Điểm trung bình tăng **+1,27804e−7 điểm/bước** và phạt tiện nghi có người tại Denver tăng **+1,35809e−7 điểm/bước**, vượt dung sai 1e−9. Phạt trong giờ lịch ở Denver cũng vượt dung sai. Giữ v6 Rule Version 2, **0.00941**, làm đối chứng. [Kết quả pilot và SHA-256](../../experiments/energy/v6-sat-midpoint/pilot-results.json)

## Tái lập

Chạy từ gốc repo với Python 3.12.13, `threadpoolctl` và starter-kit ở commit đã khóa. Lệnh đầu tạo trace và chạy đối chiếu lệnh. Lệnh sau chạy lại hai nhánh từ reset cho từng ca, xác minh trace đối chứng và chấm pilot.

```powershell
python -X utf8 -B -m research.energy.run_v6_sat_midpoint --starter .\starter-kit --output experiments/energy/v6-sat-midpoint/trace
python -X utf8 -B -m research.energy.pilot_v6_sat_midpoint --starter .\starter-kit --screen-trace experiments/energy/v6-sat-midpoint/trace --output experiments/energy/v6-sat-midpoint/pilot
python -X utf8 -B -m pytest -q tests/hvac
```

Kết quả dùng ba ca public train và một seed. D5 và seed 17321 nằm ngoài phép thử. Trace NPZ giữ cục bộ, còn SHA-256, số đo và mẫu lệnh lưu trong Git.
