# Tìm phương pháp tạo khoảng cách so với v23c

Ngày 13/12/2026. Nghiên cứu trên log và tài liệu có sẵn, không chạy simulator. Điểm càng thấp càng tốt.

## Kết luận

1. **Chưa hướng nào có bằng chứng giảm được ít nhất 2% trên Kaggle so với v23c (0.00936).** Ba phương pháp bên dưới là giả thuyết đáng đo, không phải cải tiến đã chứng minh.
2. Hướng đứng đầu là **trữ lạnh bằng gió ngoài chọn theo từng phòng (T13)**. T9 bị quạt và gas sưởi lại ăn hết phần lợi. T13 nhắm đúng chỗ đó. Trần lạc quan trên tập T9 chỉ khoảng 2–2,9%, và Kaggle có thể thấp hơn nhiều vì tập ẩn có vẻ nặng về sưởi.
3. Nên chạy T13 vì một phiên Kaggle CPU là đủ để bác bỏ, không phải vì khả năng thắng cao. Phán đoán của tôi là dưới 1/3 khả năng qua cổng đầu.
4. Việc chấm cục bộ hiện nghiêng về mùa nóng. Sửa tập chấm có thể có ích hơn thêm một bộ điều khiển.

**Cách đọc số.** "Đo" là từ simulator hoặc Kaggle. "Mô hình" là từ mô hình nhiệt hai nút khớp trên log. "Suy luận" là ước tính tay. Các script nằm ở thư mục ghi chú chung, mục `t13-scripts` (đường dẫn cuối tài liệu).

## 1. Điểm đang mất ở đâu

### Tách điểm v6 (đo)

Nguồn: `experiments/hvac/study/dev/v6/*.npz`, 14 ca × 30 ngày, seed 71004; tính bằng `dec.py`. Tổng các thành phần khớp điểm thật trong khoảng 1%.

| Nhóm | Điểm | Quạt | Làm lạnh | Gas | Tiện nghi |
|---|---:|---:|---:|---:|---:|
| **Trung bình 14 ca** | 0.00905 | 12,8% | **71,7%** | 12,8% | 2,6% |
| Atlanta 4 | 0.01119 | 10,2% | 89,6% | 0,1% | 0,2% |
| Minneapolis 4 | 0.00662 | 15,3% | 76,9% | 7,7% | 0% |
| Denver 1 | 0.01817 | 6,7% | 0,2% | **76,4%** | **15,9%** |
| Phoenix 7 | 0.00699 | 16,0% | 81,5% | 1,0% | 1,5% |
| Fairbanks 6 (hè) | 0.00254 | 40,8% | 57,1% | 2,1% | 0% |
| Singapore 2 | 0.01830 | 11,6% | 88,0% | 0% | 0,4% |

Trên 8 tòa mới, 10 ngày (`T11-occupancy-recovery/v6/t11_occupancy_checkpoint.zip`), v6 đạt 0.01800: quạt 10,1%, lạnh 57,4%, gas 30,4%, tiện nghi 1,9%.

Đây là v6 chứ không phải v23c, vì chưa có log v23c đầy đủ trên máy.

### Theo giờ và theo loại tải

- **Gas dồn vào buổi sáng.** Denver 1: 03–07 giờ chiếm 48% gas, 07–12 giờ chiếm 35,5%. Thứ Hai chiếm 45%, và ở Minneapolis 4 là 63% (`cold.py`).
- **Làm lạnh gần như toàn bộ là nhiệt trong phòng.** Gió ngoài nóng chỉ chiếm 0–2% điểm (`phys.py`).
- **23–42% lưu lượng giờ làm đi vào phòng trống** (`phys.py`). Nhưng T11 nới phòng trống chỉ được −0,096%. Một [repo khác](https://github.com/AhmadArchaic/smart-buildings-penalty-audit) báo biết chính xác phòng trống cũng chỉ lợi 5,3%, còn bộ ước lượng thật thua cả 30 ca.

### Cận dưới

Mô hình hai nút (không khí và khối nhiệt) khớp trên log v7, sai số nhiệt độ 0,07–0,25 K. Bài toán tối ưu được biết trước thời tiết và số người (`rc.py`).

| Được phép đổi | Giảm so với quỹ đạo hiện tại, cùng mô hình |
|---|---:|
| Chỉ ngoài giờ làm | −11,1% |
| Cả ngày | −18,8% |

Theo ca, khi được đổi cả ngày: Atlanta −13…−18%, Minneapolis −18…−49%, Denver −25%, Phoenix −10…−21%, Singapore −5%.

**Đây là cận dưới, không phải mức đạt được.** Giả định làm cận lỏng:
- Gộp cả tòa thành một phòng, nên không thấy phòng biên phải sưởi lại.
- Biết trước tương lai.
- Tải vỏ, nội nhiệt, gió ngoài và người giữ như log. Nội nhiệt 10 W/m² giờ làm và 70 W/người.
- COP lạnh 3,5; gas bằng công suất burner; quạt 200 Pa khi trữ lạnh.
- Riêng sai lệch mô hình đã là −9% khi giữ nguyên quỹ đạo, nên không so các số trên trực tiếp với điểm thật.

Có hai mốc kéo kỳ vọng xuống:
- Luật chỉ dùng quá khứ, cùng mô hình, được −3,7…−4,2% (`cl.py`).
- T9 đo trên simulator thật được **−0,784%** khi chọn mức tốt nhất sau khi biết kết quả (`origin/track/t9:reports/tracks/t9.md`).

### Vì sao T9 không lấy được phần trữ lạnh (đo, phân tích mới)

Nguồn: `t9_nights.csv` phiên 2, tính bằng `t9an.py` và `t9ceil.py`.

| Ca, mức M3, sáu đêm | Điện lạnh | Điện quạt | Gas |
|---|---:|---:|---:|
| building_train_2/atlanta_3 | −80,4 kWh | +63,4 kWh | +98,6 kWh |
| building_train_5/fairbanks_5 | −88,1 kWh | +45,0 kWh | +16,6 kWh |

- 20/72 đêm vừa mát vừa có làm lạnh đáng kể hôm sau (ngoài trời đêm dưới 20 °C, điện lạnh trên 30 kWh). Chúng chiếm 17% tổng điểm. Trần T9 trên riêng các đêm này là 4,2%.
- Trên các đêm đó, M3 giảm 9,1% điện lạnh và M4 giảm 22,2%, nhưng điểm chỉ đổi −0,10% và −0,04%.
- Số bước có AHU bị **một phòng lạnh chặn** là 1.967, so với 883 bước có xả. Một bước có thể thuộc cả hai nhóm.
- Nếu trữ lạnh **không tốn thêm gas** và quạt chỉ ở mức tối thiểu (giả định chênh 5 K), giữ nguyên phần điện lạnh đã giảm, tổng điểm 72 đêm sẽ giảm 0,9% ở M3, **2,0% ở M4**, 2,9% ở M5. Đây là trần lạc quan của việc sửa T9.

## 2. Vì sao mô phỏng và Kaggle lệch nhau

| Thay đổi | Cục bộ | Kaggle |
|---|---:|---:|
| v0 → v3 | −1,594% | −0,94% |
| v3 → v4 | −0,128% | +0,95% |
| v3 → v6 | −1,80% (so với v4) | −0,32% |
| v6 → v7 | −0,1…−0,2% mỗi ca | +0,96% |
| v6 → v23c | −0,754% | −0,53% |
| v22 → v23b | −1,57% | +0,11% |
| v22 → v24 | −1,78% | 0% |
| v6 → v23a | **+3,11%** (8 tòa mới) | **−1,06%** |

Nguồn: `origin/main:docs/experiments/kaggle-results.md`, `reports/versions/v3.md`, `v4.md`, `origin/main:reports/energy/score_budget_v7.md`, `track/t6:reports/tracks/t6.md`, `origin/track/v21-v24-tung-ban:tools/sim_search/README.md`, `T11-occupancy-recovery/v23a/bao_cao.md`. Kaggle làm tròn tới 0.00001, tức khoảng 0,1%. Điểm v22–v24 và v23c do chủ dự án cung cấp.

**Giả thuyết khớp nhất là tỷ trọng nóng/lạnh.** Dev nhóm có 72% điểm từ làm lạnh. Tập ẩn có vẻ nặng về sưởi:
- pid_water cục bộ là 0.0541 trung bình năm khí hậu (`starter-kit/baseline_returns.json`), Kaggle khoảng 0.064–0.074. Fairbanks cục bộ là 0.0785.
- [Một repo công khai](https://github.com/neelsirivara/neurips2026-smart-buildings) ước gas chiếm khoảng 77% điểm Kaggle. Đây là suy luận của họ và bảng gốc không cộng đúng 100%, nên chỉ xem là gợi ý.

| Giả thuyết | Khớp | Không khớp |
|---|---|---|
| Tập ẩn lạnh hơn | v6 co lợi; v23a thắng Fairbanks, thua Phoenix và Singapore cục bộ | v23b, v24 |
| Kịch bản dò quá ngắn (5 ngày so với 30) | v23b, v24 | v6, đã chấm đủ 30 ngày |
| Vài ca thiếu công suất sưởi chi phối trung bình | v24 (Fairbanks 2 tăng 0,64%) | Chưa có log từng ca của tập ẩn để kiểm |
| Phạt tiện nghi ở ca cực đoan | v23a ở tòa nóng | v6; tiện nghi chỉ chiếm 2,6% điểm |
| Trễ quan sát khi tắt cuối ca | v4, v7, theo cơ chế ở [arXiv 2611.33656](https://arxiv.org/abs/2611.33656) mục B.3 | Chưa kiểm chứng trên log nhóm |

Không giả thuyết nào giải thích hết. Đây là đọc sau khi đã biết điểm, nên chưa phải kết luận nhân quả.

### Cách chấm cục bộ đề xuất

1. Chấm trên **hai khối bằng nhau**, khóa trước: khối nhẹ từ dải thời tiết chính thức chưa dùng để dò, khối khắc nghiệt gồm mỗi tòa một tháng lạnh và một tháng nóng.
2. Mỗi ca **8.640 bước**, trung bình đều như Kaggle.
3. Luôn báo riêng nhóm sưởi và nhóm lạnh. Bản nào chỉ thắng một nhóm thì coi là rủi ro.
4. **Không chỉnh trọng số theo điểm Kaggle.** Chỉ so thứ hạng các bản cũ một lần, sau khi khóa tập.

Cơ sở: [arXiv 2611.33656](https://arxiv.org/abs/2611.33656) dùng 18 ca nhẹ và 18 ca khắc nghiệt. Sai số log giữa tỷ số cục bộ và Kaggle của họ không quá 0,0096 trên 10 cặp phiên bản. Kết quả này thuộc về bộ điều khiển của họ, nhóm chưa tái lập.

## 3. Tài liệu và mã công khai

Các điểm dưới đây do tác giả tự báo.

| Nguồn | Điều học được | Giới hạn |
|---|---|---|
| [arXiv 2611.33656](https://arxiv.org/abs/2611.33656) | Nhận dạng trực tuyến kèm prior mặt bằng. Bỏ cả hai mất 20–42%. Xả đêm mở lớn ở phòng ấm, mức sàn ở phòng khác | Kaggle 0.00961–0.00996, kém v23c |
| [neelsirivara](https://github.com/neelsirivara/neurips2026-smart-buildings) | Tối ưu biết trước được 12,2% trên 7 ca sưởi, nhưng phần cuối tuần chỉ lấy được khoảng 1/10. Luật khởi động tiết kiệm tối đa 2,6% gas | 0.01018; xả đêm hại một ca Fairbanks đông |
| [DatHoang-git](https://github.com/DatHoang-git/kaggle-smart-building-comp) | **0.00920, tốt hơn v23c 1,7%**, cùng nền HBD | Bản có nhận dạng nhưng thiếu thành phần "L3a" chỉ đạt 0.00941. Tài liệu của họ không nói rõ L3a làm gì, nên không thể quy 0.00920 cho nhận dạng |
| [AhmadArchaic](https://github.com/AhmadArchaic/smart-buildings-penalty-audit) | Bỏ sàn chống đóng băng 0.00983 → 0.00962 | HBD đã thả nổi ban đêm sẵn |
| [arXiv 2609.12853](https://arxiv.org/abs/2609.12853), [2609.05822](https://arxiv.org/abs/2609.05822), [2608.19804](https://arxiv.org/abs/2608.19804) | MPC không cần học trước, RL ngẫu nhiên hóa miền, thích nghi | Không có kết quả trên cuộc thi này |

Không đọc được thảo luận và bảng xếp hạng Kaggle vì trang trả về trống.

Vòng 1 có lỗ hổng tính gas khi điểm đặt nước nóng lên xuống răng cưa. Bộ kit cục bộ đã vá (`starter-kit/smart_buildings/smart_control/simulator/boiler.py`). **Không dùng lỗ hổng này.**

Ý "phòng ấm mở lớn, phòng khác ở sàn" đã có trong arXiv 2611.33656. Nhóm phải trích dẫn và không nhận đó là phần mới.

## 4. Ba phương pháp

### Hạng 1. T13: trữ lạnh chọn theo phòng

**Cơ chế.** Mỗi phòng chỉ được xả khi phần điện lạnh dự kiến tránh được lớn hơn tiền quạt cộng rủi ro sưởi lại. Với 1 m³/s gió ở 200 Pa, quạt tốn khoảng 444 W, còn mỗi K chênh lệch trữ được tối đa 345 W điện lạnh tương đương. Vì vậy phải có `η × ΔT > 1,3 K`, với η là phần lạnh thật sự dùng được hôm sau. Policy ước η riêng từng phòng từ tải lạnh hôm trước và phần trữ đã hiện thực trong chính kịch bản đó.

| Mục | Nội dung |
|---|---|
| Nhắm vào | Điện lạnh, 57–72% điểm cục bộ, có thể chỉ khoảng 17% trên Kaggle |
| Trần | Mô hình −3,7…−4,2% với luật nhân quả. Trên đêm T9: khoảng −2…−2,9% nếu không mất gas |
| Kỳ vọng Kaggle | Suy luận: −0,2…−0,7%, nếu tỷ lệ chuyển giống v6 (0,32/1,80 ≈ 0,18) |
| Khác T9 | T9 xả đồng loạt, dừng cả AHU vì một phòng lạnh, damper tối đa 0,35. T13 chọn phòng, không để phòng lạnh chặn AHU, và có nhánh biết trước để đo trần |
| Khác bản rút ngắn xả gió | T13 đổi phòng nào được xả, không chỉ đổi thời lượng |
| Dữ liệu | Log T9 để thiết kế; một phiên Kaggle mới để đo |
| Thời gian | Công thức kín theo phòng, dự kiến thêm dưới 1 ms mỗi bước; chưa đo |
| Rủi ro | Phòng ở sàn damper 10% vẫn nhận gió lạnh; gas sáng hôm sau; tập ẩn ít tải lạnh |
| Phần mới cho paper | Luật hòa vốn theo phòng, có hệ số hiện thực học ngay trong kịch bản, cùng phép rẽ nhánh đo trần. Xả theo phòng ấm không phải phần mới |

### Hạng 2. Quan sát viên hai nhịp cho nhiệt độ phòng

**Cơ chế.** Tách nhiệt khối chậm khỏi nhiễu nhanh do người và nắng, rồi dùng độ bất định để đặt nhiệt độ sát biên hơn.

| Mục | Nội dung |
|---|---|
| Nhắm vào | Cả sưởi lẫn lạnh, nên ít phụ thuộc khí hậu nhất trong ba hướng |
| Trần | Mô hình: giữ sát biên thêm 0,1 K giảm khoảng 1,0% do phía nóng và 0,2% do phía lạnh trên dev; riêng Denver 1 là 1,9% ở phía lạnh (`sens.out`) |
| Khác T5 | T5 dùng RLS với prior hình học và biên RMS, đạt 0.00946. Hướng này không dùng prior hình học và tách hai tốc độ |
| Dữ liệu | Log có nhiệt độ đo từng phòng; log v7 hiện chỉ có nhiệt độ trung bình |
| Thời gian | Dự kiến 1–3 ms mỗi bước; T5 tốn trung bình 2,0 ms |
| Rủi ro | Trùng T12; phạt tiện nghi ở ca khó; đã có cách tương tự công khai |
| Phần mới cho paper | Yếu hơn T13, trừ khi chứng minh được độ bất định chuyển được giữa các tòa |

Nên chờ T12. Nếu T12 cho thấy biên an toàn là nút thắt thì hướng này lên hạng 1.

### Hạng 3. Hồi phục buổi sáng theo công suất

**Cơ chế.** Chọn thứ tự phòng và giờ bật theo công suất coil còn lại, tổn thất gió ngoài và khoảng cách tới biên, nhất là sáng thứ Hai.

| Mục | Nội dung |
|---|---|
| Nhắm vào | Gas sáng, 48% gas của Denver 1 trong 03–07 giờ |
| Trần | Khoảng 2,6% gas theo neelsirivara. Nếu gas chiếm 77% điểm Kaggle thì tương ứng khoảng 2% |
| Khác T4, T7, v24 | Phân phối công suất giữa các phòng thay vì chỉ dời giờ bật của cả tòa hoặc AHU |
| Dữ liệu | Log từng phòng ở tuần lạnh, gồm Minneapolis |
| Thời gian | Dự kiến dưới 2 ms mỗi bước |
| Rủi ro | v12 chỉ hòa ở 0.00940, v24 hòa với v22; trần công khai đã thấp |
| Phần mới cho paper | Phân bổ công suất hồi phục theo phòng |

**Vì sao T13 vẫn đứng đầu dù Kaggle có vẻ nặng về sưởi:** đây là hướng duy nhất có phép đo trên simulator của nhóm chỉ ra cụ thể phần lợi mất ở đâu. Nếu chủ dự án chỉ quan tâm điểm Kaggle, chờ T12 rồi chọn hạng 2 là lựa chọn hợp lý hơn.

## 5. Phép thử rẻ nhất cho T13

### K1: đo trần, một phiên Kaggle CPU

- Dùng lại cách rẽ nhánh của T9, trên 8/12 ca T9 có làm lạnh từ 30 kWh trở lên. M3 của T9 không đổi điểm ở bốn ca còn lại, nên tính chúng là 0 và giữ nguyên mẫu số 72 đêm.
- So sáu nhánh: v6; T9-M3 để nối với số cũ; chọn phòng theo dữ liệu quá khứ với damper 0,35 và 1,0; thêm trữ trong giờ làm; và nhánh được biết trước phòng nào cần lạnh.
- v23c chạy vòng kín trên cùng ca và seed làm đối chứng.
- Khoảng 142.000 bước. Theo log T11 (274–835 giây cho 2.880 bước), ước tính 4–11 giờ CPU, chia cho số tiến trình song song.

| Trần trên 72 đêm | Quyết định |
|---|---|
| Dưới 1% | Bác bỏ T13, dừng |
| 1% tới dưới 2% | Không đạt mục tiêu tạo khoảng cách. Dừng, báo chủ dự án |
| Từ 2% và luật nhân quả lấy được ít nhất một nửa | Sang K2 |
| Từ 2% nhưng luật nhân quả lấy dưới một nửa | Dừng; trần cần thông tin tương lai |

### K2: xác nhận trên tòa khác

- Tập phát triển là tòa train 1, 2, 5, 7. Tập xác nhận là tòa train 4, 8 và hai ca Minneapolis sinh thêm. Không có tòa nào ở cả hai tập.
- 11 ca × 8.640 bước, so v6, v23c, v6+T13 và v23c+T13.
- **Đạt** khi v23c+T13 giảm ít nhất 2% so với v23c, không ca nào tăng quá 0,5%, nhóm sưởi không tăng quá 0,2%, và tiện nghi ăn không quá 25% phần tiết kiệm.
- **Dừng** khi giảm dưới 0,5%. Khoảng giữa 0,5% và 2% để chủ dự án quyết định và ghi rõ là chưa đạt mục tiêu.

Chi tiết nằm trong `docs/codex_prompt_t13_gap_method.md`. **Chưa giao Codex, chờ chủ dự án chọn.**

## Điều chưa kiểm được

- Chưa có log v23c đủ 30 ngày, nên phần tách điểm dựa trên v6.
- K1 không có Minneapolis. Minneapolis mùa nóng thuộc tập bị cấm hoặc đã giữ cho giao thức khác. K2 chỉ có Minneapolis 2 và 3, từ tháng 2 và tháng 4.
- T9 đo từng đêm rẽ từ v6. Lợi ích nhiều đêm liên tiếp chưa đo.
- Tỷ trọng khí hậu thật của tập ẩn chưa biết.

## Tái lập

Script: `~\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_f05287d9-a3b0-4949-947b-6dcd0274067c\t13-scripts\`. Đây là script phân tích tạm, có đường dẫn cố định, chỉ đọc log. Dữ liệu T9: `~\.codex\worktrees\t9\neurips-2026-smart-buildings-planning\experiments\energy\t9-kaggle\api-a6e136da\output-v2\t9_nights.csv`.
