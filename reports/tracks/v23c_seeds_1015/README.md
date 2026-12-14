# V23c · Vì sao điểm 1015/minneapolis_2 nhạy với lịch người?

**Ưu tiên kiểm tra khả năng đưa các phòng hồi nhiệt chậm vào vùng tiện nghi trước 06h và duy trì đến 08h.** Số người trong tòa không đủ để dự báo phạt. Khi vị trí người đến khác nhau, bộ chấm lấy trung bình trên những người đang có mặt, nên vài phòng lệch nhiệt có thể làm điểm đổi mạnh. Tăng sưởi toàn tòa có rủi ro vì năng lượng và carbon đã chiếm 92,7% điểm trung bình của ca.

## Dữ liệu và đồng hồ

[Benchmark F](../v23c_seeds.md), [Kaggle CPU v1](https://www.kaggle.com/code/tung12122006/v23c-seeds-cpu/versions/1). Phân tích lại 8.064 bước, 43 phòng, cùng initial_sha và bốn lịch khác nhau. Không chạy thêm mô phỏng. Thời gian theo đồng hồ simulator. Có người trong bốn ngày 21–24/02/2023. Mỗi cửa sổ lấy đầu và loại cuối.

Báo cáo F dùng giờ phát lệnh time. Ở đây dùng measured, thời điểm trạng thái mà reward truy vấn occupancy, muộn hơn 5 phút. Vì vậy [06h,10h) gồm lệnh 05:55–09:50. Dùng giờ lệnh sẽ bỏ mốc đo 06:00 và thêm 10:00. Phạt tiện nghi buổi sáng bình quân đổi từ 2.025,03 sang 2.115,43 **µđ**. Một µđ là 0,000001 điểm tuần, mọi khoản bên dưới đều chia cho 2.016 kể cả khi xét cửa sổ nhỏ.

| Seed | Điểm tuần | Người TB 06–10h | Phạt 06–06:30 | Phạt 06–08h | Phạt 06–10h | Phạt cả tuần |
|---|---:|---:|---:|---:|---:|---:|
| 73001 | 0,03686781 | 36,49 | 196,63 | 766,28 | 1.441,91 | 2.040,31 |
| 73002 | 0,03808623 | 40,88 | 571,30 | 1.774,23 | 2.609,14 | 3.332,32 |
| 74111 | 0,03780901 | 40,36 | 968,03 | 1.878,46 | 2.505,11 | 3.106,16 |
| 74112 | 0,03717958 | 34,85 | 372,50 | 1.286,03 | 1.905,57 | 2.431,94 |

Các cửa sổ trên lồng nhau. Từ 73001 tới 73002, điểm xấu đi 1.218,42 µđ, trong đó tiện nghi tăng 1.292,01, năng lượng giảm 11,47 và carbon giảm 62,12. Nếu chỉ đổi ca này trong 10 ca, điểm trung bình tăng 0,00012184. Chênh lệch phạt sáng là 1.167,23 µđ, riêng ngày 21 và 24 đóng góp lần lượt 672,74 và 415,83 µđ.

## Cơ chế và bằng chứng

Starter 1fb75606, smart_buildings/smart_control/reward/base_setpoint_energy_carbon_reward.py và setpoint_energy_carbon_regret.py. Độ lệch d của phòng là khoảng cách đến dải nhiệt của bước đó, bằng 0 trong dải. Ban ngày dải là 294–297 K. Mỗi người chịu hàm mất mát d/5 khi d ≤ 5 K và 1 + ((d−5)/5)² khi vượt 5 K. Bộ chấm nhân trung bình theo người với 0,6. Khi tòa trống, phạt bằng 0. Trong log này, 0,12 × deviation_people / people tái tạo phạt từng bước có người với sai số tuyệt đối dưới 10⁻⁸. Một người duy nhất lệch 1 K trong một bước đóng góp 59,52 µđ tuần, bằng trường hợp cả 20 người đều lệch 1 K.

**Thí dụ rõ nhất là lần đo đầu tiên ngày 21/02 lúc 06:00.** Cho tới mốc này, nhiệt độ trung bình, công suất gas và quạt khớp từng bước giữa bốn seed. Tại mốc đo, cả bốn có 293,479 K, gas 993,1 kW và quạt 39,4 kW.

| Seed | Phòng có người | Số người | Lệch trung bình theo người (K) | Phạt bước (µđ tuần) |
|---|---|---:|---:|---:|
| 73001 | Trống | 0 | — | 0 |
| 73002 | 11, 23, 36, 38 | 4 | 0,991 | 58,99 |
| 74111 | 29 | 1 | 2,558 | 152,28 |
| 74112 | 20, 33, 37 | 3 | 0 | 0 |

- Lúc 06:10 cùng ngày, 73001 và 73002 đều có tám người. Chỉ ba phòng có người trùng nhau (11, 38, 39). Nhiệt độ trung bình tòa lệch dưới 0,001 K nhưng độ lệch theo người là 0,602 và 1,179 K. Phạt bước tương ứng 35,83 và 70,16 µđ. Đây là bằng chứng trực tiếp chống lại cách giải thích chỉ dựa vào số người.
- Ngày 23 lúc 06:00, trung bình tòa của 74111 đạt 294,584 K, nhưng người duy nhất ở phòng 27 lệch 2,230 K, mất 132,73 µđ. Ba seed còn lại đều có người và phạt bằng 0. Hai bước một người ở phòng 29 và 27 chiếm 29,4% phạt nửa giờ đầu của 74111 cộng dồn bốn ngày. Chưa đủ căn cứ gán hai phòng này là điểm yếu cố định.
- Ngày 21 từ 08–10h, 73002 có trung bình 60,17 người và 74111 có 54,67 người. Nhiệt độ trung bình tòa cùng xấp xỉ 294,526 K, phạt vẫn chênh 462,03 so với 275,34 µđ. Rủi ro kéo dài sau đợt đến đầu tiên.

## Phân rã biến thiên

Tính tỷ trọng của thành phần X bằng Cov(X, điểm tuần) / Var(điểm tuần) qua bốn seed. Với các thành phần cộng thành điểm, tỷ trọng cộng thành 100%, có thể âm khi bù trừ. Đây là phân rã kế toán trên mẫu, không phải ước lượng tác động nhân quả.

| Khoản | TB (µđ) | Tỷ trọng phương sai |
|---|---:|---:|
| Tiện nghi 06:00–06:30 | 527,12 | 44,72% |
| Tiện nghi 06:30–07:00 | 364,57 | 15,36% |
| Tiện nghi 07:00–08:00 | 534,56 | 25,59% |
| Tiện nghi 08:00–09:00 | 393,16 | 7,01% |
| Tiện nghi 09:00–10:00 | 296,03 | 3,30% |
| Tiện nghi ngoài 06–10h | 612,25 | 10,40% |
| Năng lượng cả tuần | 10.335,99 | −1,10% |
| Carbon cả tuần | 24.421,99 | −5,29% |

Phạt 06–10h chiếm 77,6% phạt tiện nghi và 95,98% phương sai điểm tuần. Nếu trừ khoản này khỏi log, SD mẫu còn 96,91 thay vì 559,96 µđ. Đây chỉ là phép kiểm tra số học. Thay đổi controller sẽ làm thay đổi cả các khoản còn lại.

Trong 768 bước sáng của bốn ngày × bốn seed có 40 bước với 1–5 người, đóng góp 20,86% phương sai điểm tuần. 601 bước với hơn 20 người đóng góp 57,41%. Hai cách chia theo thời gian và số người chồng lấn. Không cộng hai bảng phân loại với nhau.

## Đề xuất kiểm tra tiếp theo

1. **Đo trước khi chỉnh.** Ghi riêng cho từng phòng từ 03–10h nhiệt độ và hai setpoint của reward, lệch lạnh/nóng, estimate, low/high, lead_scale, thời điểm engaged, độ mở van, lưu lượng, áp suất, nhiệt độ nước và công suất yêu cầu so với cấp được. Sau 10h vẫn giữ điểm cả tuần. Đối chiếu dự báo ở 05:55 với lần đo 06:00. Log hiện có phân bố người theo phòng nhưng chỉ có nhiệt độ trung bình tòa và độ lệch tuyệt đối gộp. Không thể xác định dấu lệch của phòng 29 hay 27, hay khẳng định van đã bão hòa. Trung bình dưới 294 K vào 21 và 24, công suất gas cao và công suất lạnh bằng 0 buổi sáng hai ngày này ủng hộ giả thuyết hồi nhiệt thiếu ở một số phòng.
2. **Nếu lệch lạnh và còn công suất**, thử tăng dự phòng hồi nhiệt có điều kiện cho phòng có tốc độ phục hồi thấp. [Lịch v23c](../../../hvac/policies/v1_modular/schedule.py) tính lead chung từ độ lệch lớn nhất, điều chỉnh lead_scale sau khi vào giờ tiện nghi và dùng quỹ dự phòng 3 bước. Thử dịch hạn đạt nhiệt sớm thêm 1–2 bước riêng cho phòng dự báo còn thiếu ở 06h. Dùng cảm biến, ước lượng quán tính và lịch tiện nghi hiện tại. Không dùng seed, ID phòng cố định hay người sẽ đến. Khi đã đạt dải, giảm dần dự phòng và theo dõi tái lệch tới 08h.
3. **Nếu đã chạm giới hạn**, kiểm tra [điều phối](../../../hvac/policies/v1_modular/dispatch.py) và [nước nóng](../../../hvac/policies/v1_modular/hot_water.py) để phân biệt thiếu lưu lượng, thiếu nhiệt nước và sai ước lượng. Khi đã bão hòa kéo dài, thử bắt đầu sớm hơn có điều kiện thay vì tăng yêu cầu ngay lúc 06h. Nếu log cho thấy quá nóng thì loại giả thuyết thiếu sưởi cho phòng đó.
4. **Đánh giá ghép cặp.** Giữ nguyên cả bốn seed trên 1015, sau đó kiểm tra 1014 và phần còn lại của T6, thêm seed chưa dùng trước khi chọn. So điểm toàn tuần, từng thành phần, ca xấu nhất và độ phân tán. Ví dụ giảm 10% phạt 06–08h tương đương 142,63 µđ, chỉ bằng 0,41% chi phí năng lượng cộng carbon cả tuần. Nếu các khoản khác tăng quá mức đó, lợi ích mất hết. Đây là ngưỡng hòa vốn giả định, chưa phải kết quả cải tiến.

## Tái lập

Chạy [analyze_1015.py](../../../research/energy/v23c_seeds/analyze_1015.py) với ZIP gốc trong research/energy/v23c_seeds/run/result. [Từng bước](morning.csv), [từng ngày](daily.csv), [phân rã](components.csv). Chỉ bốn seed trên một tuần với bốn ngày có người. Log không tách hoàn toàn hiệu ứng thay đổi trọng số các phòng khỏi nhiệt do người tỏa ra và phản hồi điều khiển ở các bước sau.
