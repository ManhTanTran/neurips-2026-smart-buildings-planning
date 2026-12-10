# Pilot bộ quan sát RLS và Geometry Prior trên v6 Rule

**Dừng cả B và C ở pilot.** Cả hai nhánh đổi lệnh dưới tải. Điểm ghép cặp tăng 0,303% với B và 0,165% với C. Cả hai tăng phạt tiện nghi ở Denver 6. B tăng +8,153e-06 và C tăng +1,169e-05 điểm phạt mỗi bước có người, vượt dung sai +1,0e-9. Vòng dev 14 cặp dừng ở cổng pilot.

## Đối chứng và thiết kế đã khóa

- **A** chạy trực tiếp v6 Rule Version 2, bài **#59612289**, điểm Kaggle **0.00941**. Kaggle API xác nhận trạng thái hoàn tất và điểm công khai. Notebook tải đúng Version 2 khớp từng ô với bản cục bộ. SHA-256 của bản cục bộ là `e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b`, bản tải về là `f6c7c7c74ba01387f602e3dbc62d9081b693165bd34c26c189291ee9ef0c3ab0`. Trên 6.048 quan sát vòng kín của A, hai bản khớp từng byte ở cả hai mảng lệnh, kể cả lệnh trên nhánh kiểm tra tắt RLS. [Notebook đã nộp](https://www.kaggle.com/code/tantranmanh/smart-buildings-v6-rule?scriptVersionId=380435058) · [Notebook cục bộ](../../kaggle_submission/v6_rule.ipynb)
- **B** thay bộ quan sát nhiệt bằng RLS Phase 3 với khởi tạo mặc định. **C** dùng cùng RLS và khởi tạo năm tham số nhiệt theo từng phòng từ Geometry Prior. B và C dùng cùng diện tích, chiều dài tường và liên kết phòng từ metadata công khai. C áp dụng Ridge trên 23 đặc trưng hình học và dùng neo Bayesian của cấu hình có prior trong Phase 3. Với Denver 6 và Phoenix 4, fold được tái dựng từ 293 phòng ở các tòa train 1, 2, 4, 5, 7 theo đúng thu thập, nhận dạng nhân quả và Ridge của Phase 3. Minneapolis 1 dùng checkpoint triển khai nguyên bản học trên sáu tòa train. Tòa 0500 được sinh công khai từ seed 500 và nằm ngoài sáu tòa đó. [Mã nguồn và báo cáo Phase 3](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/b2598ab1393a0c5d476dbaf250dd0c52c183cce0/reports/phase3_rls_ml_prior.md) · [Biên nhận huấn luyện](../../experiments/energy/v6-geometry/training_receipt.json)
- RLS cập nhật từ cảm biến, lịch và lệnh đã áp dụng có bù trễ hai bước. Đóng góp dẫn nhiệt vỏ và liên phòng được đưa vào hạng tải của bài toán CMA. Quy tắc preflush, 15 thiết lập CMA, chốt áp suất Phoenix, cách phát lệnh và biên tiện nghi v6 được giữ. Biên rủi ro RMS riêng của nhánh ML Phase 3 tắt. Preflush tiếp tục chạy trong hồi phục, nên số lần bật có thể đổi theo dự báo và quỹ đạo nhiệt mới.
- Khóa ba ca trước khi chấm tại commit `5d9e760`. Mỗi nhánh bắt đầu với một môi trường và trạng thái policy mới, seed người **72001**, seed toàn cục **1701**, bước **5 phút**. Trong từng ca, SHA-256 trạng thái đầu và chuỗi số người từng phòng khớp A/B/C. Cả ba nhánh tái lập lệnh qua 288 bước sau reset. Lượt chạy lại Denver khớp toàn bộ số đo và checksum ở cả bốn mốc. Denver A có **45 bước preflush** trong 732 bước can thiệp. [Manifest và SHA-256](../../experiments/energy/v6-geometry/manifest.json)
- Bật RLS 732 bước đến 19:00 ngày thứ ba, sau đó trở lại bộ quan sát gốc đã theo dõi song song bằng chính lệnh thực và quan sát của nhánh. Tất cả chạy 2.016 bước để kiểm tại bốn mốc. Điểm so sánh lấy đến bước **1.152**, gồm **420 bước hồi phục**, theo quy tắc chênh bồn <0,10 K và cửa sổ chung đã khóa. Gas bù nhiệt dùng bồn nóng nhất cùng ca và hàm tính điểm ở bước cuối. [Số đo mọi mốc](../../experiments/energy/v6-geometry/results.json)

## Chênh lệch sau hồi phục

Điểm càng thấp càng tốt. Tổng điểm là âm tổng reward qua cả can thiệp và hồi phục. Điểm mỗi bước được tính với trọng số tiện nghi 0,6, chi phí năng lượng 0,2 và carbon 0,2. Phạt tiện nghi trong bảng lấy trên bước vừa trong lịch 06:00–19:00 vừa có người. Chi phí điện và gas tính bằng USD theo biểu giá simulator. Carbon tính bằng kg. Dòng trung bình ghép cặp cho các ca trọng số bằng nhau.

| Ca | Cặp | Δ phạt tiện nghi/bước có người | Δ chi phí (USD) | Δ carbon (kg) | Δ tổng điểm đo | Δ điểm đo/bước | Δ điểm đã bù/bước |
|---|---|---:|---:|---:|---:|---:|---:|
| Denver 6 | B−A | +8,153e-06 | +0,3331 | +0,1556 | +0,019320 | +0,000016771 | +0,000016771 |
| Denver 6 | C−A | +1,169e-05 | -0,2307 | -0,1003 | -0,004849 | -0,000004209 | -0,000004209 |
| Denver 6 | C−B | +3,537e-06 | -0,5638 | -0,2559 | -0,024169 | -0,000020980 | -0,000020980 |
| Phoenix 4 | B−A | -1,510e-06 | +0,2611 | +0,1289 | +0,013432 | +0,000011659 | +0,000011659 |
| Phoenix 4 | C−A | -1,318e-06 | -0,5105 | -0,2337 | -0,021376 | -0,000018555 | -0,000018555 |
| Phoenix 4 | C−B | +1,926e-07 | -0,7715 | -0,3626 | -0,034808 | -0,000030215 | -0,000030215 |
| Minneapolis 1 · tòa 0500 | B−A | -9,683e-07 | +2,9714 | +12,6708 | +0,089351 | +0,000077562 | +0,000077562 |
| Minneapolis 1 · tòa 0500 | C−A | -4,154e-06 | +2,1707 | +14,6631 | +0,092654 | +0,000080429 | +0,000080429 |
| Minneapolis 1 · tòa 0500 | C−B | -3,186e-06 | -0,8007 | +1,9924 | +0,003303 | +0,000002868 | +0,000002868 |
| **Trung bình** | B−A | +1,892e-06 | +1,1885 | +4,3184 | +0,040701 | +0,000035331 | +0,000035331 |
| **Trung bình** | C−A | +2,073e-06 | +0,4765 | +4,7764 | +0,022143 | +0,000019221 | +0,000019221 |
| **Trung bình** | C−B | +1,814e-07 | -0,7120 | +0,4579 | -0,018558 | -0,000016109 | -0,000016109 |

| Ca | Nhánh | Bước có người | Phạt/bước có người | Chi phí (USD) | Carbon (kg) | Tổng điểm đo | Điểm đo/bước | Điểm đã bù/bước | Bồn cuối (K) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Denver 6 | A | 465 | 4,192e-06 | 86,4724 | 45,5360 | 4,239020 | 0,003679705 | 0,003679705 | 328,872 |
| Denver 6 | B | 465 | 1,235e-05 | 86,8055 | 45,6916 | 4,258340 | 0,003696475 | 0,003696475 | 328,872 |
| Denver 6 | C | 465 | 1,588e-05 | 86,2417 | 45,4357 | 4,234171 | 0,003675495 | 0,003675495 | 328,872 |
| Phoenix 4 | A | 465 | 2,981e-06 | 209,2097 | 109,4212 | 10,387902 | 0,009017276 | 0,009017276 | 330,330 |
| Phoenix 4 | B | 465 | 1,471e-06 | 209,4708 | 109,5501 | 10,401334 | 0,009028936 | 0,009028936 | 330,330 |
| Phoenix 4 | C | 465 | 1,663e-06 | 208,6993 | 109,1875 | 10,366526 | 0,008998721 | 0,008998721 | 330,330 |
| Minneapolis 1 · tòa 0500 | A | 465 | 1,234e-04 | 799,8394 | 3.991,7032 | 25,645877 | 0,022262046 | 0,022262046 | 349,967 |
| Minneapolis 1 · tòa 0500 | B | 465 | 1,224e-04 | 802,8108 | 4.004,3740 | 25,735228 | 0,022339608 | 0,022339608 | 349,967 |
| Minneapolis 1 · tòa 0500 | C | 465 | 1,193e-04 | 802,0101 | 4.006,3663 | 25,738532 | 0,022342475 | 0,022342475 | 349,967 |

## Lệnh cuối đổi dưới tải

A, B và C phát lệnh qua cùng action spec. Đếm theo bước với ngưỡng 1e-6 cho lệnh liên tục trong miền chuẩn hóa. Xác nhận tải bằng điện quạt và lưu lượng đo cho phía gió, công suất coil và bơm cho phía nước. Cột theo loại đếm riêng từng nhóm, nên một bước có thể xuất hiện ở nhiều nhóm.

| Ca | Cặp | Can thiệp · đổi / dưới tải (732 bước) | Hồi phục · đổi / dưới tải (420 bước) | Loại lệnh đổi dưới tải trong can thiệp |
|---|---|---:|---:|---|
| Denver 6 | B−A | 365 / 361 | 186 / 186 | bật/tắt AHU 41, nhiệt gió cấp 66, áp suất gió 42, hồi gió 55, damper 359 |
| Denver 6 | C−A | 373 / 369 | 179 / 179 | bật/tắt AHU 52, nhiệt gió cấp 102, áp suất gió 53, hồi gió 70, damper 367 |
| Denver 6 | C−B | 363 / 361 | 182 / 182 | bật/tắt AHU 45, nhiệt gió cấp 83, áp suất gió 45, hồi gió 47, damper 357 |
| Phoenix 4 | B−A | 336 / 336 | 176 / 176 | nhiệt gió cấp 4, áp suất gió 1, hồi gió 1, damper 336 |
| Phoenix 4 | C−A | 336 / 336 | 176 / 176 | nhiệt gió cấp 6, hồi gió 1, damper 336 |
| Phoenix 4 | C−B | 336 / 336 | 176 / 176 | nhiệt gió cấp 6, áp suất gió 1, damper 336 |
| Minneapolis 1 · tòa 0500 | B−A | 373 / 373 | 225 / 225 | nhiệt gió cấp 113, áp suất gió 157, hồi gió 71, damper 373, áp suất bơm 324, nhiệt nước 5, van reheat 373 |
| Minneapolis 1 · tòa 0500 | C−A | 373 / 373 | 224 / 224 | nhiệt gió cấp 123, áp suất gió 186, hồi gió 70, damper 373, áp suất bơm 324, nhiệt nước 7, van reheat 373 |
| Minneapolis 1 · tòa 0500 | C−B | 373 / 373 | 225 / 225 | nhiệt gió cấp 64, áp suất gió 131, hồi gió 24, damper 373, áp suất bơm 324, nhiệt nước 4, van reheat 373 |

| Mốc (bước) | Denver 6 · B−A / C−A (K) | Phoenix 4 · B−A / C−A (K) | Minneapolis 1 · B−A / C−A (K) |
|---|---:|---:|---:|
| 1152 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0,0000 / 0,0000 |
| 1440 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0,0000 / 0,0000 |
| 1728 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0,0000 / 0,0000 |
| 2016 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0,0000 / 0,0000 |

Bảng trên dùng độ lớn chênh nhiệt bồn. JSON lưu riêng điểm, chi phí, carbon trong đoạn hồi phục và chênh nhiệt phòng cuối kỳ.

## Denver 6 theo từng bước

**Điều khiển trong giờ có người gây hai cụm phạt cuối ca.** Khi lấy lệnh A trong các cửa sổ 17:00–17:50 của 14 và 15/08, cả B và C đều hết phạt ở hai cửa sổ, dù giữ nguyên quỹ đạo của từng nhánh đến 17:00, gồm cả preflush sáng và trạng thái nhiệt đã tích lũy. Preflush có ảnh hưởng gián tiếp khác nhau giữa hai cấu hình RLS. Trong 732 bước can thiệp, cả ba bản có 45/47/51 bước preflush tương ứng A/B/C, và số bước vừa preflush vừa có người là 0. [Số đo từng bước, theo phòng và đối chứng](../../experiments/energy/v6-geometry/denver6_diagnosis.json)

### Khi nào và phòng nào

Chỉ số bước bắt đầu từ 1. Mốc giờ là giờ simulator. Lệnh phát lúc đầu bước, còn reward ghi nhiệt độ và mức có người ở mốc sau lệnh 5 phút. Các số trong bảng là tổng chênh lệch phạt tiện nghi trong cụm.

| Ngày | Bước phát lệnh | Giờ phát lệnh | Giờ bắt đầu cửa sổ reward | B−A | C−A | Phòng đóng góp chính |
|---|---:|---|---|---:|---:|---|
| 14/08 | 423–431 | 17:10–17:50 | 17:15–17:55 | +0,003792 | +0,005053 | 1, 16, 25, 27 |
| 15/08 | 711–717 | 17:10–17:40 | 17:15–17:45 | +0,001133 | +0,001674 | 1, 13, 25 |

Hai cụm chiếm **96,0%** phần tăng gộp B−A và **98,3%** phần tăng gộp C−A, tính trước khi trừ các bước cải thiện. Sáng 15/08, phạt từ 06:00–08:55 theo giờ phát lệnh giảm từ **0,001419** ở A xuống **0,000200** ở B và **0,000168** ở C. Phần cải thiện sáng làm chênh lệch cả ca nhỏ hơn chênh lệch ở hai cụm.

Đỉnh chung là **bước 426**, lệnh 17:25 ngày 14/08, reward 17:30. Phạt của A/B/C lần lượt bằng **0 / 0,000751 / 0,000880**. Toàn bộ phạt trong giờ có người của sáu lượt bật/tắt preflush là do **vượt biên nóng**. Ví dụ phòng 16 có biên **23,850 °C**, nhiệt độ lúc chấm của A/B/C lần lượt là **23,785 / 23,877 / 23,880 °C**. Ở mốc ra lệnh, B/C ước lượng phòng này **23,826 / 23,829 °C**, thấp hơn nhiệt độ simulator cùng mốc khoảng **0,048 / 0,047 K**. Lưu lượng thực của phòng 16 giảm từ **0,0891 m³/s** ở A xuống **0,0834 m³/s** ở cả B và C. Các AHU phục vụ phòng bị phạt vẫn chạy và các phòng này chưa được đánh dấu trống ở hai bước đỉnh 426 và 714.

### Đối chứng thay lệnh vào cuối ca

Chạy lại đúng seed và lệnh B/C đến 17:00, xác nhận lệnh, nhiệt độ phòng và phạt trước can thiệp khớp trace gốc. Từ 17:00 đến hết lệnh 17:50, phát lại chuỗi lệnh theo giờ, rồi kết thúc lượt. Với thử nghiệm chỉ thay một nhóm, phần còn lại lấy từ trace B/C tương ứng. Nhóm AHU gồm bật/tắt, nhiệt độ gió cấp, áp suất tĩnh và hồi gió. Bảng dùng **10⁻³ điểm phạt cộng dồn**.

| Ngày | Nhánh | Lệnh gốc | Thay toàn bộ bằng A | Chỉ thay nhóm AHU | Chỉ thay damper |
|---|---|---:|---:|---:|---:|
| 14/08 | B | 3,792 | 0 | 3,148 | 4,818 |
| 14/08 | C | 5,053 | 0 | 2,558 | 46,974 |
| 15/08 | B | 1,133 | 0 | 14,935 | 0 |
| 15/08 | C | 1,674 | 0 | 14,689 | 56,732 |

Thay damper đủ để xoá phạt riêng ở B ngày 15/08. Ở ba lượt còn lại, kết quả phụ thuộc cách phối hợp giữa lệnh AHU và damper. Các phép thay một nhóm có thể làm phạt tăng khi lệch với nhóm còn lại. Đây là đối chứng trên chuỗi lệnh cố định trong cửa sổ ngắn.

### Ảnh hưởng gián tiếp của preflush

Chạy A/B/C với preflush tắt từ đầu đến hết hồi phục, cùng seed và lịch 465 bước có người. Tương tác là chênh lệch ghép cặp khi bật trừ chênh lệch ghép cặp khi tắt. Bảng dùng **điểm phạt trung bình mỗi bước có người**.

| Cặp | Preflush bật | Preflush tắt | Tương tác bật − tắt |
|---|---:|---:|---:|
| B−A | +8,153e-06 | +9,392e-06 | −1,239e-06 |
| C−A | +1,169e-05 | +4,743e-06 | +6,947e-06 |
| C−B | +3,537e-06 | −4,649e-06 | +8,186e-06 |

Phạt của B và C vẫn tăng so với A khi tắt preflush. Với B, bật preflush thu hẹp phần phạt tăng. Với C, bật preflush làm phần phạt tăng lớn hơn và đổi dấu C−B. Phép bật/tắt toàn lượt đo ảnh hưởng lên quỹ đạo và tương tác với RLS trên ca Denver này. Phép phát lại lệnh A cho thấy điều khiển trong giờ là nguyên nhân trực tiếp của hai cụm phạt lớn.

Có thể tái lập bằng [trình chạy chẩn đoán](../../research/energy/diagnose_v6_denver.py) với cùng `--starter`, `--downloaded` và `--output` như pilot. Chạy `--arm A/B/C` từng nhánh, mỗi nhánh một lần bật mặc định và một lần thêm `--without-preflush`. Sau đó chạy B/C với `--replace-with-a 14` và `15` cho từng nhóm `--replace-group all`, `ahu` và `damper`. Dùng `--output` trỏ vào thư mục trace và `--summary <tệp.json>` để tổng hợp.

## Quyết định theo tiêu chí đã khóa

| Tiêu chí | B so với A | C so với A |
|---|---|---|
| Có bước đổi lệnh dưới tải | Đạt | Đạt |
| Điểm đo và điểm bù nhiệt giảm trung bình | Trượt | Trượt |
| Tiện nghi của từng ca trong dung sai | Trượt | Trượt |
| Mỗi ca có mức tăng điểm tối đa 1% | Đạt | Đạt |
| Chênh bồn từng ca dưới 0,10 K | Đạt | Đạt |

**Đóng góp của hình học qua C−B.** Điểm đã bù trung bình đổi -1,611e-05 điểm/bước (-0,138%). Chênh từng ca là Denver 6 -2,098e-05, Phoenix 4 -3,021e-05, Minneapolis 1 · tòa 0500 +2,868e-06. Phạt tiện nghi có người ở Denver đổi +3,537e-06 điểm/bước so với B. Trên tòa ngoài tập huấn luyện, prior giảm phạt tiện nghi và chi phí so với B. Carbon tăng 1,9924 kg và điểm tổng tăng 0,003303 so với B. Lợi ích về điểm của prior xuất hiện ở hai ca train giữ lại và chưa lặp lại ở ca ngoài tập.

## Biến thể D dùng v6 Rule trong giờ có người

**D xoá phạt ở cả hai cụm cuối ca Denver.** Qua hồi phục, điểm giảm **0,241% so với A** và **0,127% so với C**. Phạt tiện nghi mỗi bước có người giảm lần lượt **40,4%** và **84,3%**. Đây là kết quả của một ca Denver 6. [Số đo, chênh lệch theo cặp và checksum](../../experiments/energy/v6-geometry/denver6_occupied_controller.json)

D giữ cấu hình C ngoài giờ tiện nghi trong 732 bước đầu. Khi cờ công khai `comfort_mode_now` bật, D tính lệnh trực tuyến bằng bộ quan sát và đường điều khiển gốc v6 Rule, kể cả bước trong lịch có số người bằng 0. Cả hai bộ quan sát theo dõi cùng lệnh thực đã phát của D. Khi rời giờ tiện nghi, RLS tiếp tục với trạng thái đã cập nhật. Từ bước 733, cả C và D dùng bộ quan sát gốc như pilot. Quy tắc preflush, ngưỡng và cách phát lệnh giữ nguyên.

A, C và D dùng `building_train_8/denver_6`, seed người **72001**, cùng trạng thái đầu và chuỗi người theo phòng. Mỗi nhánh chạy 2.016 bước để đối chiếu SHA-256 của A và C với pilot gốc. Báo cáo chấm đúng mốc **1.152 bước**, gồm 732 bước can thiệp và **420 bước hồi phục**, với **465 bước có người trong lịch**. A và C tái lập từng byte mảng lệnh và quan sát. D dùng đường v6 ở cả **312 bước theo lịch tiện nghi trong thời gian can thiệp**. Tại sáu bước kiểm tra, lệnh D khớp từng byte khi chạy trực tiếp notebook v6 từ cùng trạng thái điều khiển của D.

| Nhánh | Điểm/bước sau hồi phục | Tổng điểm | Phạt/bước có người | Chi phí (USD) | Carbon (kg) | Bước preflush khi can thiệp |
|---|---:|---:|---:|---:|---:|---:|
| A · v6 Rule | 0,003679705 | 4,239020 | 4,192e-06 | 86,4724 | 45,5360 | 45 |
| C · RLS + Geometry Prior | 0,003675495 | 4,234171 | 1,588e-05 | 86,2417 | 45,4357 | 51 |
| D · C dùng v6 Rule trong giờ tiện nghi | **0,003670833** | **4,228800** | **2,498e-06** | 86,2724 | 45,4481 | 49 |

| Cặp | Δ điểm/bước | Δ phạt/bước có người | Δ chi phí (USD) | Δ carbon (kg) | Bước đổi lệnh dưới tải khi can thiệp |
|---|---:|---:|---:|---:|---:|
| C−A | −4,209e-06 | +1,169e-05 | −0,2307 | −0,1003 | 369 |
| D−A | −8,872e-06 | −1,694e-06 | −0,2000 | −0,0879 | 369 |
| D−C | −4,663e-06 | −1,338e-05 | +0,0307 | +0,0123 | 325 |

| Cửa sổ lệnh | Phạt cộng dồn A | Phạt cộng dồn C | Phạt cộng dồn D |
|---|---:|---:|---:|
| 14/08, 17:00–17:50 | 0 | 0,005053 | 0 |
| 15/08, 17:00–17:50 | 0 | 0,001674 | 0 |

Trong cửa sổ preflush sáng đầu, C và D có cùng 17 bước kích hoạt và khớp từng byte ở lệnh cuối. Trong cả can thiệp, trạng thái kích hoạt theo AHU khác ở 6 bước sau khi hai quỹ đạo nhiệt đã tách. Cả ba có 72 bước preflush trong hồi phục. Nhiệt bồn cuối kỳ khớp **328,871890 K**, nên điểm đo bằng điểm đã bù. Riêng đoạn hồi phục, điểm/bước của A, C và D lần lượt là **0,002839526**, **0,002832827** và **0,002834757**. D giữ phần lớn lợi ích về chi phí và carbon của C so với A. Phần giảm phạt tiện nghi giúp D có tổng điểm thấp hơn C trên toàn cửa sổ.

[Tái lập phép thử D](../../research/energy/run_denver_occupied_controller.py) bằng `python -X utf8 -m research.energy.run_denver_occupied_controller` với cùng `--starter`, `--downloaded` và `--output` như pilot. Chạy riêng từng `--arm A`, `C` và `D`, rồi bỏ `--arm` để tổng hợp.

## Tái lập

Đã chạy đạt 21 kiểm thử HVAC và 17 kiểm thử EDA với fixture starter-kit chuẩn cho EDA.

Dùng Python 3.12 với NumPy 2.0.2, SciPy 1.16.3 và scikit-learn 1.6.1. Checkout starter-kit tại commit `1fb75606d12e016463fbc63de704967c5b2bf9d5` và lấy ref `origin/feat/ml-hbd-phase0-7` để nạp mã Phase 3 đã ghim. Với tòa 0500, sinh `minneapolis_1` bằng [YAML đã lưu](../../experiments/energy/v6-geometry/building_0500.yaml) trong generator của starter-kit. Dùng đường dẫn tương đối dấu `/` trong bốn binding `weather_csv_path`, `floor_plan_filepath`, `zone_map_filepath`, `metrics_path` và lưu config UTF-8/LF. Hai mảng tái sinh và config đã chuẩn hóa đều khớp SHA-256 manifest.

Tải `tantranmanh/smart-buildings-v6-rule/2` bằng Kaggle API. Chạy từ gốc repo với simulator đã cài trong môi trường Python hoặc đặt `PYTHONPATH` trỏ vào starter-kit.

```powershell
$cases = 'building_train_8/denver_6', 'building_train_8/phoenix_4', 'building_0500/minneapolis_1'
foreach ($case in $cases) {
    python -X utf8 -m research.energy.run_v6_geometry_pilot --starter $starter --downloaded $version2 --output $output --case $case
}
python -X utf8 -m research.energy.run_v6_geometry_pilot --starter $starter --downloaded $version2 --output $output
```

Fold B8 có SHA-256 `8c4b9e5c4a5deaf082759449a05b8a0469c39250eb3e9f590a277e96c915ac32`. Checkpoint triển khai cho tòa 0500 có SHA-256 `65a010f2fa1483b922a6e542e62b78d643a1df45ce550bf44e6b2be1202c6938`. Để tái dựng fold, xuất source `research` ở `b2598ab` vào thư mục tạm, đặt liên kết `starter-kit` đã ghim và chạy [script tạo fold](../../research/energy/rebuild_v6_geometry_fold.py) từ bản sao script ở gốc thư mục tạm.
