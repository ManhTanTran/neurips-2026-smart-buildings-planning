# P0 · Chẩn đoán hệ sưởi v23c trên 1015/minneapolis_2

[Phiên Kaggle CPU riêng tư số 1](https://www.kaggle.com/code/tung12122006/v23c-p0-1015-cpu/versions/1) hoàn tất ngày 14/12/2026. **99,99% phạt tiện nghi 06–10h đến từ phòng quá lạnh.** Một nhóm phòng hồi nhiệt chậm lặp lại giữa các seed. Người đến các phòng này sớm hay muộn quyết định phần lớn chênh lệch điểm. Van và bơm cùng chạm giới hạn ở các bước chiếm 76,01% phạt. Bồn nước đã đạt nhiệt độ đặt trong toàn bộ các bước có phạt.

![Diễn biến nhiệt độ phòng 27 và tám phòng chịu phạt lớn nhất](p0.png)

## Đối chiếu với lần F

Giữ nguyên v23c g01-02, tám tham số kiểm tra trực tiếp trên instance. Mỗi lượt chạy một tiến trình mới, Python 3.12.13, starter 1fb75606d12e016463fbc63de704967c5b2bf9d5, uv.lock, chỉ đổi RNG occupancy. Bộ ghi đọc biến cục bộ khi policy trả lệnh, thu công suất từ phép tính thực của simulator và đọc reward sau bước. Không thay đổi controller, không truy vấn thêm lịch người.

| Seed | Điểm 2.016 bước | Phạt 06–10h (µđ tuần) | Tỷ lệ phạt khi van và bơm cùng tối đa |
|---|---:|---:|---:|
| 73001 | 0,0368678111 | 1.441,91 | 80,24% |
| 73002 | 0,0380862305 | 2.609,14 | 88,17% |
| 74111 | 0,0378090145 | 2.505,11 | 66,26% |
| 74112 | 0,0371795776 | 1.905,57 | 68,98% |

Cả bốn khớp tuyệt đối điểm, initial_sha, occupancy_sha, zone_sha và action_sha với [lần F](../v23c_seeds.md). Đủ 102.340 dòng, 4 seed × 7 ngày × 85 mốc × 43 phòng, không trùng khóa. Đối chiếu theo từng mốc tổng người, nhiệt độ trung bình, phạt gộp với log F và tổng công suất dàn sưởi với nhiệt rút từ bồn. Dữ liệu ghi từ 03:00 tới cả 10:00 mỗi 5 phút theo measured, muộn hơn lệnh time 5 phút. Phân tích phạt dùng [06:00,10:00) trong 21–24/02/2023, bốn ngày có người. Một µđ là 0,000001 điểm tuần. Tỷ trọng phạt là tổng phạt các dòng thỏa điều kiện chia cho tổng phạt, không phải tỷ lệ thời gian.

## Phòng nào mất tiện nghi?

Bình quân 2.115,43 µđ phạt sáng, gồm 2.115,22 do lạnh và 0,21 do nóng. Sáu phòng 27, 19, 30, 40, 17 và 32 chiếm 83,41%. Hai AHU 3 và 4 phục vụ các phòng chiếm 74,82% phạt. Tại 06:00 các ngày 21, 22, 23, 24 lần lượt có 19, 9, 7, 19 phòng dưới 294 K ở từng seed.

- Phòng 27 chiếm 21,79%, lạnh cả 768/768 mốc 06–10h kể cả khi trống. Nhiệt độ cao nhất trong cửa sổ chỉ 293,262 K. Tại đúng 10:00, cả 16 lần đo vẫn dưới 294 K. Ngày 23 lúc 06:00, seed 74111 có một người tại đây, nhiệt độ 291,770 K, mất 132,73 µđ chỉ trong một bước.
- Phòng 29, ngày 21 lúc 06:00, seed 74111 có một người ở 291,442 K, mất 152,28 µđ. Cùng lúc seed 74112 có ba người ở các phòng khác và không mất điểm tiện nghi.
- Phòng 19 đóng góp 676,9 µđ cho 73002 nhưng chỉ 51,8 µđ cho 74112. [Phân rã theo phòng và seed](room_seed.csv) giúp phân biệt phòng lạnh dai dẳng và phòng đóng góp lớn tùy lịch người.

### Ghép chéo lịch và quỹ đạo nhiệt

Giữ quỹ đạo nhiệt từng phòng theo bước, thay trọng số người bằng từng lịch đã đo. Tại mỗi bước tính 0,6 lần trung bình theo người của d/5 nếu độ lệch d ≤ 5 K, hoặc 1 + ((d−5)/5)² nếu d > 5 K. Phòng trống có trọng số 0. Lấy tổng chia 2.016. [Ma trận 4 × 4](cross.csv) có hàng là seed nhiệt độ và cột là seed lịch. Đường chéo tái tạo kết quả thật.

| So với 73001 | Δ phạt sáng | Phần do đổi trọng số người | Phần do đổi quỹ đạo nhiệt |
|---|---:|---:|---:|
| 73002 | +1.167,23 | +1.154,59 | +12,64 |
| 74111 | +1.063,20 | +1.065,21 | −2,00 |
| 74112 | +463,66 | +416,81 | +46,86 |

Đơn vị µđ. Trung bình hai thứ tự thay lịch trước và thay nhiệt trước để chia phần tương tác. Với cặp cực trị 73001–73002, trọng số người giải thích 98,92% chênh phạt sáng. Đây là phép tính hậu kiểm. Muốn biết quỹ đạo mới khi thay hành động phải chạy mô phỏng mới.

## Kiểm tra bão hòa

| Điều kiện trên cùng phòng và cùng bước | Phần phạt sáng |
|---|---:|
| Nhiệt độ gió ra cách trần 308,15 K không quá 0,01 K khi sưởi | 98,32% |
| Bơm nước đạt ít nhất 99,9% của 20 bar | 87,98% |
| Van mở ít nhất 99,9% và bơm cùng tối đa | 76,01% |
| Cửa gió mở ít nhất 99,9% | 23,98% |
| AHU cắt lưu lượng do tổng yêu cầu vượt khả năng | 0% |
| Áp suất gió đạt ít nhất 99,9% của 2.000 Pa | 0% |
| Bồn tăng hết tốc độ nhưng chưa đạt nhiệt độ đặt | 0% |

Các điều kiện chồng lấn. Ở mọi dòng có phạt, nước cấp 349,967 K đã đạt mức boost. Trong 03–06h, mỗi buổi có bốn bước bồn chạm tốc độ tăng 2,5 K/5 phút và chưa tới đích. Không có bằng chứng thiếu nhiệt từ bồn ngay khi bị phạt. Áp suất gió tối đa quan sát trên dòng bị phạt chỉ 800 Pa. Khi van và bơm cùng tối đa, công suất thực đã đạt ít nhất 99,24% trần phía nước tại nhiệt độ gió vào hiện tại. Tăng lưu lượng gió đơn độc có thể làm giảm nhiệt độ gió ra khi nhiệt nước cấp cho dàn đã hết dư địa. Khi cửa gió mở hết nhưng phía nước còn dư địa, vẫn có thể thử tăng áp suất gió có điều kiện, tính cả điện quạt và ảnh hưởng các phòng cùng AHU.

**Ví dụ phòng 27 ngày 21 lúc 06:00, seed 73001.** Phòng trống, 288,542 K, dự báo 288,550 K, mục tiêu 294,05 K. Van 100%, bơm 20 bar, cửa gió khoảng 94%, áp suất gió 800 Pa, nước 349,967 K và gió ra 308,149 K. Công suất cấp 38,59 kW. Để đạt mục tiêu ngay trong một bước với lưu lượng đã chọn, mô hình ước tính cần 163,27 kW. Con số này chỉ diễn tả độ khó của việc bắt kịp trong 5 phút. Đây không phải công suất cần duy trì ở trạng thái ổn định.

Trên các dòng đóng góp 99,70% phạt, sai số tuyệt đối dự báo nhiệt một bước dưới 0,1 K. Mô hình đã dự báo thấp hơn mục tiêu thấp ít nhất 0,05 K trên các dòng đóng góp 99,94% phạt. Áp lực chính là thời gian và khả năng hồi nhiệt. Sai số dự báo nhiều bước vẫn chưa được đo.

## Lần ngắt sưởi trước 06h

Ngày 21/02, cả bốn seed có cùng chuỗi sau. Nhiệt độ là trung bình 43 phòng, công suất là tổng công suất nhiệt các dàn.

| Giờ lệnh | Giờ đo | engaged | Công suất (kW) | Nhiệt độ (K) |
|---|---|---:|---:|---:|
| 04:25 | 04:30 | 1 | 684,9 | 291,274 |
| 04:30 | 04:35 | 0 | 0,0 | 290,258 |
| 04:35 | 04:40 | 1 | 500,4 | 290,533 |

[Hàm _targets](../../../hvac/policies/v1_modular/schedule.py) tính lại lead mỗi bước. Khi wait vượt lead, nó trả mục tiêu nghỉ và tắt engaged dù trước đó đang sưởi. Phòng 27 rơi từ 287,384 xuống 286,451 K sau lệnh 04:30. Không thấy lần chuyển 1→0 khác trong 03–06h của bốn ngày có người. Chưa có đối chứng để định lượng ảnh hưởng của lần ngắt lên điểm sau 06h.

## Thứ tự thử nghiệm đề xuất

1. Kiểm thử riêng việc duy trì giai đoạn hồi nhiệt đã bắt đầu trong khi còn phòng dự báo thiếu nhiệt. Dùng điều kiện nhả khi đã đủ ấm. Đo cả chi phí sớm và điểm cả tuần để biết lợi ích thực của việc tránh ngắt nhịp.
2. Ưu tiên phòng có tốc độ hồi nhiệt thấp và sắp chạm giới hạn van/bơm. Thử đưa nhiệt vào sớm hơn trong cửa sổ hiện có hoặc giảm mức hạ nhiệt ban đêm có điều kiện. Tại 24/02 đã ghi nhận engaged ở mốc 03:10, gần trần lead 2,995 giờ. Chỉ tăng hệ số lead có thể vướng trần này. Không mã hóa cứng số phòng, seed hay lịch người tương lai.
3. Tách thử nghiệm tăng áp suất gió cho nhóm cửa gió mở hết còn dư công suất nước. Kiểm tra thêm trên 1014, đủ 10 ca và seed mới. Bốn seed của một tuần chỉ hỗ trợ chẩn đoán. Chưa thử biện pháp nào trên controller.

## Tệp và tái lập

- [Notebook P0](../../../notebooks/v23c_p0_1015.ipynb), [bộ ghi](../../../research/energy/v23c_seeds/p0.py), [phân tích](../../../research/energy/v23c_seeds/analyze_p0.py), [biểu đồ](../../../research/energy/v23c_seeds/plot_p0.py).
- [Theo thời gian](timeline.csv), [phòng 27](room27.csv), [43 phòng](rooms.csv), [tỷ trọng bão hòa](limits.csv), [phân rã lịch người](delta.csv).
- ZIP gốc trong research/energy/v23c_seeds/run/p0_result/v23c_p0_1015.zip có SHA-256 797807396528d30b155fcac86637b1a53b4a6faaff428ca123a7c4bd575e4dc9. Bốn CSV gzip ghi nhiệt độ K, áp suất nước bar, áp suất gió Pa, lưu lượng m³/s, công suất W. need_net_w và need_coil_w là ước tính một bước trước khi cắt công suất, plan_coil_w là lựa chọn sau giới hạn, coil_w là thực cấp. Các trường bồn, bơm và burner_w lặp theo phòng tại mỗi thời điểm, chỉ lấy một lần khi tổng hợp. Chạy analyze_p0.py rồi plot_p0.py với ZIP P0 và F tại thư mục run tương ứng.
