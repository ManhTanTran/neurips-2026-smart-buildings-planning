# Làm mát sớm bằng gió ngoài trên nền CMA-ES

A là notebook đã đạt **0.00944** trên Kaggle. B và C giữ nguyên ô mã chính của A, gồm 15 tham số `g04-06` và chốt áp suất Phoenix. B thêm quy tắc làm mát sớm. C dùng cùng cơ chế và thay quyết định bật/tắt bằng checkpoint R0 của Phase 5. Điểm thấp hơn là tốt hơn.

## Bảng A/B/C

| Nhánh | Notebook | Bản cha | Thay đổi duy nhất | SHA-256 | Pilot ghép cặp | Bước đổi lệnh AHU | Điểm local | Phiên bản và trạng thái Kaggle | Điểm Kaggle |
| --- | --- | --- | --- | --- | --- | ---: | ---: | --- | ---: |
| A | [energy-hbd-cma.ipynb](../../kaggle_submission/energy-hbd-cma.ipynb) | HBD có chốt Phoenix | 15 tham số CMA-ES | `46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b` | Denver 6 / Phoenix 4 | 0 / 0 | 0.00369751 / 0.00836813 | Version 1 · đã chấm | **0.00944** |
| B | [v6_rule.ipynb](../../kaggle_submission/v6_rule.ipynb) | A | Thêm làm mát sớm theo quy tắc | `e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b` | Denver 6 / Phoenix 4 | 411 / 0 | 0.00360822 / 0.00836813 | [Version 2](https://www.kaggle.com/code/tantranmanh/smart-buildings-v6-rule?scriptVersionId=380435058) · `59612289` · đã chấm | **0.00941** |
| C | [v6_ml.ipynb](../../kaggle_submission/v6_ml.ipynb) | A | Cùng cơ chế như B, quyết định bằng R0 | `94ce56b7ce6e011606effcbd9d685223bd8b58fbb4379bd681ebbd6b7dc2e94c` | Denver 6 / Phoenix 4 | 402 / 0 | 0.00361893 / 0.00836813 | [Version 2](https://www.kaggle.com/code/tantranmanh/smart-buildings-v6-ml?scriptVersionId=380434827) · `59612270` · đã chấm | **0.00941** |

`v4_last_step` có mốc **0.00953** theo yêu cầu thí nghiệm. B và C dùng A làm bản cha.

## Thiết kế đã khóa

- **B và C.** Cửa sổ tối đa 3,5 giờ trước ca công khai. Lịch phải ở ngoài giờ tiện nghi, chưa đến lúc CMA khởi động và không có người. Trung bình gió ngoài 24 giờ gần nhất phải cao hơn biên dưới tiện nghi trừ 2,0 K để tránh làm mát trong ngày thiên về sưởi. Gió ngoài cần thấp hơn nhiệt độ phòng trung bình 1,0 K và thấp hơn biên trên 1,5 K. Các ngưỡng lấy từ cổng economizer Phase 5 `b2598ab`.
- **Lệnh AHU.** Khi chạy, dùng 200 Pa theo mốc thấp nhất Phase 5, 0% hồi gió, đặt nhiệt gió cấp 305 K để coil lạnh tắt và đóng van sưởi. Biên dừng bằng biên dưới cộng 0,25 K. Giới hạn damper theo dự báo cân bằng nhiệt một bước của A, tối đa 35% và luồng gió tối đa 20 m³/s mỗi AHU. Khi quyết định tắt hoặc nhóm phòng chạm biên an toàn, dùng lệnh từ A.
- **B.** Chọn bật khi ít nhất một phòng cách biên trên tối đa 0,75 K hoặc đã vượt biên đó. Ngưỡng dùng một nửa khoảng 1,5 K dành cho gió ngoài trong Phase 5 để ưu tiên phòng sắp có tải lạnh. Khóa trước khi tạo phiên bản Kaggle.
- **C.** Chọn bật khi trung bình giá biên nhiệt `λ` vượt 0,3 và ít nhất một phòng vượt 0,5, theo `hbd_value_policy.py` tại `b2598ab`. `λ > 0` biểu thị nhiệt độ phòng tăng sẽ làm chi phí dự báo tăng. `J` là đầu ra giá trị, ghi để kiểm tra. C chỉ dùng hai đầu ra của checkpoint và giữ cách tạo lệnh của B.

## Kiểm tra notebook đóng gói

Replay từ A trên `building_train_8/denver_6`, seed 72001, 864 bước. Khi tắt tính năng, B khớp từng byte của hai mảng lệnh qua cả 864 bước. Reset và chạy lại khớp với policy mới. Khi bật, 107 bước trực tiếp dùng lệnh gió ngoài và 438 bước có lệnh AHU khác A trên cùng chuỗi quan sát, kể cả ảnh hưởng lịch sử lệnh lên bộ quan sát. Lần đầu ở bước 246 tính từ 0, khoảng 02:30, còn 3,5 giờ đến lịch có người. Cả 3 AHU dùng gió ngoài **287,60 K**, **200 Pa**, tắt sưởi và lạnh cơ khí. B mất **0,65 ms/bước** trung bình và **1,29 ms** ở P95 tính cả kiểm tra action spec trong replay.

C cũng khớp 864 bước khi tắt tính năng và khớp với policy mới sau reset. C chọn chạy ở 6 bước và trực tiếp đổi lệnh AHU ở 3 bước sau khi kiểm tra điều kiện từng AHU. Lần đầu ở bước 262 lúc 03:50, với hai AHU ở **200 Pa**, gió ngoài **286,03 K**, tắt sưởi và lạnh cơ khí. `λ` trung bình 0,31589, `λ` cao nhất 0,73086 và `J` trung bình 23,32369. Suy luận bước đó mất 0,78 ms. Trung bình và P95 của C lần lượt là 1,02 và 1,89 ms/bước.

B và C ra quyết định khác nhau ở **101 bước** trên cùng trace. Lần đầu ở bước 246, B bật vì có phòng trong khoảng 0,75 K tính từ biên trên, còn C tắt vì `λ` trung bình **0,04918** dưới ngưỡng **0,3**. `λ` cao nhất là 0,94013 và `J` trung bình là 6,68483.

Cửa sổ đối chứng `building_train_8/phoenix_4` dùng cùng seed và số bước. A, B và C khớp checksum lệnh cả lượt. Trong 92 bước qua cổng lịch, cổng nhiệt gió ngoài đều chặn.

Đã chạy ô khởi tạo, các ô policy và lệnh gọi `SmartBuildingsInferenceServer(SubmissionPolicy).run(...)` của từng notebook. Kiểm tra cục bộ dùng stub để xác minh khởi tạo entry point và truyền action thật qua `action_spec` của simulator công khai. Các lượt replay kiểm tra cả dạng mảng, kiểu dữ liệu, miền giá trị, reset và số bước phải dùng lệnh dự phòng do lỗi. Không có bước nào dùng lệnh dự phòng do lỗi.

Hai kiểm thử hồi quy v3 có sẵn đều đạt. Version 1 được tạo qua API. Lịch sử Kaggle sau đó ghi nhận một lượt Version 2 cho mỗi ứng viên trong khoảng 00:06–00:07 ngày 10/12/2026 (UTC+7). Đã tải lại cả Version 1 và Version 2 của hai notebook. Từng ô đều khớp notebook cục bộ. Cả hai dùng CPU, tắt Internet và gắn dữ liệu cuộc thi. Trình theo dõi tiếp tục với hai mã mà Kaggle đã cấp để tránh nộp trùng.

Cả hai lượt chạy notebook Version 2 đã hoàn tất trên ca công khai kèm theo `building_train_1/atlanta_2`. Gateway ghi 8.641 bước cho mỗi lượt, 790 giây cho B và 689 giây cho C. Reward của ca này trong log lần lượt là `-0.0026` và `-0.0027`. Điểm leaderboard được cập nhật khi các bài nộp qua bước chấm riêng của Kaggle.

## Nguồn đặc trưng và kiểm tra R0

Checkpoint triển khai `research/models/value_model_v1.json` và prior `research/models/geometry_prior_v1.json` đều từ `b2598ab` và được nhúng trực tiếp. Mô hình chuẩn hóa 25 cột theo `scaler_mean` và `max(scaler_scale, 1e-6)`, rồi chạy hai mạng `tanh` float64 với lớp cuối tuyến tính. Không tải tệp lúc suy luận.

| Cột theo thứ tự checkpoint | Nguồn và đơn vị |
| --- | --- |
| `d_air`, `d_mass`, `s_lo`, `s_hi` | Nhiệt độ không khí và khối nhiệt từ bộ quan sát RLS, chênh trung tâm dải hoặc vượt biên, K |
| `d_oat`, `d_oat_ema24`, `oat_trend6`, `oat_swing24`, `econ_headroom` | Cảm biến gió ngoài theo AHU ánh xạ sang phòng, hiệu số và thống kê nhân quả, K |
| `now_flag`, `hours_to_start`, `hours_to_end`, `hod_sin`, `hod_cos`, `is_weekday` | Lịch công khai và đồng hồ quan sát. Số giờ đã chia 6 và 13 theo hàm đặc trưng gốc. |
| `elec_weight_now`, `elec_weight_peak_delta` | Tỷ số chi phí điện/gas và chênh so với 14:00 từ `AlignedCostModel` của Phase 5 |
| `u_ext_per_m2`, `k_mass_per_m2`, `cap_per_m2`, `u_int_per_m2` | RLS và prior hình học, giá trị dẫn nhiệt W/(m²·K). Nhiệt dung `300 / gain / area` chặn ở 500–15.000 J/(m²·K) rồi chia 5.000. |
| `ext_perim_ratio`, `is_corner`, `is_released`, `occ_frac` | `zone_map`, dấu hiệu phòng trống và số người quan sát được. Tỷ phần người chuẩn hóa theo đỉnh đã thấy. |

RLS chỉ đọc metadata công khai, cảm biến và lịch sử lệnh đã áp dụng có bù trễ hai bước. C gọi lại A nếu metadata hình học rơi vào chế độ dự phòng hoặc thiếu quan sát lịch/người. Notebook giữ ghi công nmindui và giấy phép Apache 2.0 của HBD. Trên 107 bước suy luận, sai số tuyệt đối lớn nhất so với mã tham chiếu là `1,83e-13` ở đặc trưng, `1,66e-11` ở `J` và `6,13e-12` ở `λ`. Với ma trận đầu vào giống hệt, cả hai đầu ra khớp từng phần tử.

## Pilot ghép cặp

Cả sáu lượt dùng seed 72001 và 864 bước, gồm 312 bước trong giờ tiện nghi. Trong từng ca, checksum trạng thái đầu và đường số người khớp giữa A, B và C. Bảng dùng các thành phần phạt có trọng số trung bình mỗi bước. Cột đợt/bước đếm các đợt liên tiếp và số bước thực sự phát lệnh gió ngoài. Nền `building_train_8` nằm trong dữ liệu huấn luyện checkpoint, nên pilot chủ yếu xác nhận hành vi và chi phí phục hồi. D5 được giữ cho vòng xác nhận cuối.

| Pilot | Bản | Tổng | Tiện nghi | Năng lượng | Carbon | Tiện nghi trong giờ | Đợt/bước kích hoạt | Bước khác lệnh AHU so A | Giây/lượt | P95 suy luận (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Denver 6 | A | 0.00369751 | 0.00000222 | 0.00299828 | 0.00069702 | 0.00000614 | 0/0 | 0 | 26,25 | 1,69 |
| Denver 6 | B | **0.00360822** | 0.00000194 | **0.00291702** | 0.00068927 | 0.00000536 | 14/81 | 411 | 23,54 | 1,69 |
| Denver 6 | C | 0.00361893 | **0.00000133** | 0.00293587 | **0.00068172** | **0.00000369** | 12/72 | 402 | 23,65 | 1,91 |
| Phoenix 4 | A | 0.00836813 | 0.00000082 | 0.00680224 | 0.00156507 | 0.00000228 | 0/0 | 0 | 24,09 | 1,58 |
| Phoenix 4 | B | 0.00836813 | 0.00000082 | 0.00680224 | 0.00156507 | 0.00000228 | 0/0 | 0 | 24,71 | 1,72 |
| Phoenix 4 | C | 0.00836813 | 0.00000082 | 0.00680224 | 0.00156507 | 0.00000228 | 0/0 | 0 | 25,60 | 1,94 |

Ở Denver, **B tốt hơn A 2,41%**. **C tốt hơn A 2,13%** và **kém B 0,30%**. C giảm phạt tiện nghi trong giờ và carbon so với B, đồng thời tăng chi phí năng lượng đủ để tổng điểm xấu hơn B. Ở Phoenix, các thành phần điểm bằng nhau.

Trong ba giờ đầu mỗi ca có người ở Denver (72 bước cộng dồn), chi phí năng lượng trung bình giảm từ `0.00377330` ở A xuống `0.00237842` ở B và `0.00249676` ở C. Tổng điểm của đoạn phục hồi lần lượt là `0.00464619`, `0.00296216` và `0.00307678`. Ở Phoenix, cả ba cùng đạt `0.02507291` trên 72 bước tương ứng. Các lượt đo lại khớp checksum trạng thái đầu, số người và toàn bộ lệnh với pilot.

Lệnh kiểm tra từ gốc repo, trong môi trường Python R2 đã cài simulator.

```powershell
..\.venv-r2\Scripts\python.exe -X utf8 -m research.energy.check_preflush building_train_8/denver_6 experiments/energy/preflush/pilot_denver.json --steps 864 --ml --pilot
..\.venv-r2\Scripts\python.exe -X utf8 -m research.energy.check_preflush building_train_8/phoenix_4 experiments/energy/preflush/pilot_phoenix.json --steps 864 --ml --pilot
```

## Kết quả Kaggle và quyết định

Kaggle đã chấm xong hai bài Version 2. Có đúng một lượt cho mỗi ứng viên. Bảng dùng điểm leaderboard công khai tại lần kiểm tra lúc 06:50 ngày 10/12/2026 (UTC+7).

| So sánh | Δ điểm Kaggle | Kết quả |
| --- | ---: | --- |
| B − A | −0.00003 | Quy tắc cải thiện điểm so với CMA, giảm khoảng 0,32%. |
| C − B | 0.00000 | Bằng nhau ở độ chính xác công khai. |
| C − A | −0.00003 | Bản dùng R0 cải thiện điểm so với CMA, giảm khoảng 0,32%. |

Trên local, B dẫn C ở Denver và cả ba bản bằng nhau tại Phoenix. Trên Kaggle, cả hai ứng viên đều cải thiện so với A và cùng hiển thị 0.00941. Kết quả hiện có chưa cho thấy R0 cải thiện tổng điểm so với quy tắc.

**Giữ B (`v6_rule`) làm ứng viên thay v3.** B đạt cùng điểm công khai với C, có tổng điểm thấp hơn trên ca pilot có kích hoạt và dùng ít thành phần suy luận hơn. Giữ A làm mốc đối chứng và C làm bản đối chiếu ML. D5 vẫn dành cho vòng xác nhận cuối.
