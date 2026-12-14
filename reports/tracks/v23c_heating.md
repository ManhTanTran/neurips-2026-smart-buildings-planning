# G · Khởi động sưởi thích ứng trên v23c

**Giữ v23c.** [Kaggle CPU riêng tư, phiên bản 1](https://www.kaggle.com/code/nv101010/v23c-heating-cpu/versions/1) hoàn tất ngày 14/12/2026. G1 không đổi lệnh nào trên 20 cặp. G2 cũng không đổi lệnh trên bốn cặp sàng. Chưa đo được tác động của việc thực sự khởi động sớm. Minneapolis không cải thiện, Fairbanks giữ nguyên.

## Kiểm tra nguồn và phép đo

- Worktree từ 666e739. Notebook [v23c_heating.ipynb](../../notebooks/v23c_heating.ipynb) nhúng [mã G](../../research/energy/v23c_heating), starter 1fb75606d12e016463fbc63de704967c5b2bf9d5, Python 3.12.13 và uv.lock. SHA-256 gói mã 29dda24587eb852d022a7d4ba81499741c5aba20c668ac1bb9ebbf323c9d22d6 khớp khóa và kết quả.
- run_t6_train gọi tune_v16.run_one tạo lớp con bằng type trên hvac:v20. V20 kế thừa V6, PreflushControl và RulePreflush đi trước V3, CmaConstants, V2 và ModularHbdPolicy. PreflushControl gọi V2 rồi HbdSchedule, dispatch cũng qua preflush và chốt áp suất V2. G gọi toàn bộ đường chọn mục tiêu gốc trước khi xét sưởi. Observer giữ nguyên mô hình và lệnh nóng sau giới hạn bơm. Cờ enabled=False khôi phục hành động v23c trong kiểm thử giả.
- Mỗi instance in và assert tám giá trị g01-02 ghi trong lock.json (⟨lock.json⟩). Biên nhận [T6](t6.json) xác nhận tên, hai seed, số bước và SHA manifest, không chứa đủ tám giá trị để kiểm tra độc lập. T6 báo 0,0145785855 theo trọng số mùa đông tính trên v20. G dùng trung bình đều theo yêu cầu. Điểm public 0,00936 là số đã báo trước đây. Không nộp leaderboard hay suy diễn public.
- Mỗi lượt dùng tiến trình mới và chỉ học từ cảm biến cùng lịch sử lệnh trong ca. Bộ đo dùng phản hồi sau step để ghi log. Bốn kiểm thử giả qua, gồm kiểm tra khôi phục checkpoint. Đã kiểm tra CRC ZIP, SHA từng CSV nén, tính lại abs(mean(reward)) từng lượt và ghép case, seed, steps, initial_sha, occupancy_sha. 44 lượt duy nhất × 2.016 bước = 88.704 bước. Sàng 1015, 1014, 1010, 1011 với 73001. Sau khi khóa, tái sử dụng tám lượt liên quan trong 20 cặp T6 với 73001 và 73002.

## Kết quả

| Tập | Cặp | v23c | G | Δ điểm | Lệnh trùng |
|---|---:|---:|---:|---:|---:|
| Sàng G1 | 4 | 0,0216844072 | 0,0216844072 | 0 | 4 |
| Sàng G2 | 4 | 0,0216844072 | 0,0216844072 | 0 | 4 |
| Xác nhận G1 | 20 | 0,0145642243 | 0,0145642243 | 0 | 20 |
| Ngoài sàng G1 | 16 | 0,0127841786 | 0,0127841786 | 0 | 16 |

| Trung bình mỗi bước, cả hai bộ điều khiển | Năng lượng | Carbon | Tiện nghi | Δ từng phần |
|---|---:|---:|---:|---:|
| 20 cặp | 0,0062493487 | 0,0079043953 | 0,0004104803 | 0 |
| Ngoài sàng | 0,0056581628 | 0,0068173310 | 0,0003086848 | 0 |

Mọi cặp hòa, Δ xấu nhất bằng 0. Điểm tuyệt đối cao nhất 0,0380862305 ở 1015/minneapolis_2 seed 73002. Tập ngoài sàng vẫn thuộc T6 train.

## Vì sao không có can thiệp

Mỗi phòng lấy hai khoảng 5 phút liên tiếp có lưu lượng, coil và sưởi ròng ước tính trên 100 W, ghép applied[-2] với thay đổi cảm biến, bỏ mẫu bất thường. Dùng trung vị tối đa 12 mẫu, giảm độ tin cậy khi ít mẫu hoặc độ lệch tuyệt đối trung vị lớn. Phòng thiếu nhiệt nhất cần ít nhất hai mẫu. Trộn thời gian dự kiến cộng dự phòng với lead đã nhân lead_scale một lần. Chỉ cho phép sớm hơn tối đa 15 phút (G1) hoặc 30 phút (G2), trong trần gốc 2,994886 giờ. Giữ setback, cận trên, cooling và preflush. Quy tắc chọn tránh làm xấu Fairbanks, sau đó ưu tiên Minneapolis rồi điểm chung. Hai cấu hình không đổi lệnh nên quy tắc hòa khóa G1 theo thứ tự.

- Minneapolis có 29 và 27 bước chờ dưới ba giờ trước khi nền khởi động. Mỗi seed có 15 bước đủ điều kiện lúc chưa có mẫu. Cả 14 và 12 bước còn lại đều có nhu cầu nóng và lạnh đồng thời. Ngày 21/02 lúc 04:30 theo giờ mô phỏng, phòng chỉ số 16 có 12 mẫu, 7,3866 K/giờ, thiếu 9,4359 K. Lead tăng từ 1,499708 lên 1,517558 giờ khi còn 1,5 giờ. Đây là cơ hội duy nhất mỗi seed, bị chặn vì phòng khác cần làm mát.
- Fairbanks 1 có 24 bước chờ mỗi seed, 14 bước chưa có mẫu và 10 bước tải hỗn hợp. Không bước nào có lead mới đủ dài. Lúc 03:50 ngày 03/01 còn 2,166667 giờ, lead mới 2,163503 giờ. SHA lệnh sau validate trùng nền. Các cột heat, ahu, pump và valve_max ghi lệnh, công suất giao cho phòng là ước tính của mô hình.
- Nếu thử tiếp, nên tách quyết định theo AHU, chỉ mở nhóm thuần sưởi và kiểm tra ảnh hưởng bơm chung. Cần benchmark riêng vì thay đổi phạm vi can thiệp.

## Đêm và sáng

Trung bình tổng trong bảy ngày mỗi seed, giống nhau giữa G1 và nền. Chi phí là tổng âm reward theo giờ đồng hồ trên toàn lượt, gồm cả phần đêm ở hai đầu lượt. Không ghép riêng từng đêm trọn vẹn. Thiếu nhiệt tính theo setpoint thực của bộ chấm. Tải hỗn hợp thực nghiệm đếm bước có lệnh sưởi và điện làm mát trên 1 W.

| Chỉ số | Minneapolis 2 | Fairbanks 1 |
|---|---:|---:|
| Điểm | 0,03747702 | 0,03099446 |
| Chi phí 18–06h | 20,6764 | 15,1592 |
| Chi phí 06–12h | 37,4951 | 31,3004 |
| Chi phí 06–10h | 28,8972 | 23,6321 |
| K·phút thiếu nhiệt 06–10h, cộng phòng | 57.190,28 | 80.564,68 |
| K·phút nhân số người cả lượt | 8.965,03 | 2.246,83 |
| Phạt tiện nghi lúc có người cả lượt | 5,4156 | 2,7449 |
| Phạt tiện nghi 06–10h | 4,0641 | 2,4735 |
| Bước sưởi và làm mát đồng thời | 27 | 1 |

06–10h chiếm 79,68% tổng phạt tiện nghi v23c trên 20 lượt nền, 75,04% ở Minneapolis và 90,11% ở Fairbanks 1. Phạt gồm cả nóng và lạnh. Thời gian từ lệnh sưởi trước giờ làm tới lúc mọi phòng cùng đạt cận dưới tiện nghi không ghi nhận lần đạt nào ở Minneapolis. Fairbanks ghi nhận trung bình 326,25 và 241,67 phút trên các lần thành công theo thứ tự seed. Những lần chưa đạt bị loại khỏi trung bình.

## Tệp kiểm tra

ZIP checkpoint (⟨v23c_heating.zip⟩) · CSV (⟨cases.csv⟩) · JSON (⟨summary.json⟩) · Nhật ký (⟨v23c-heating-cpu.log⟩) · Kiểm tra lại (⟨verify.py⟩). SHA-256 ZIP 2c5a56d03c7a085ae67f4337b15dc495f54788d2d549de91872336e0251d5f61. Để tiếp tục một lô dang dở với cùng mã, gắn ZIP và điền RESUME trong notebook.
