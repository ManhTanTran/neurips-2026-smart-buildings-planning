# Research Iteration 2 — Các phase đã thử và kết quả

**Dừng lúc 21:55 ngày 07/12/2026, giờ Việt Nam.** R0–R7 đã chốt kết quả. R8.2 dừng theo yêu cầu sau khi xác minh 15/30 ca D5. Controller được giữ là **Hybrid P5**. Chưa có ứng viên nào đạt đủ điều kiện để thay nó và chưa có notebook finalist của Iteration 2.

Các bảng dùng điểm local từ simulator. Điểm mỗi ca là trị tuyệt đối của tổng reward chia cho 8.640 bước, rồi các ca được lấy trung bình với trọng số bằng nhau. Điểm càng thấp càng tốt. P90 đo phía các ca có điểm cao. D0 là dữ liệu public lịch sử, D2 dùng sàng lọc, D3 dùng chọn ứng viên, D4 dùng kiểm định theo nhóm và D5 dùng đánh giá cuối. Chênh lệch phần trăm dưới đây được tính trên cùng các ca của từng phép thử.

## R0 — Khôi phục môi trường và khóa protocol · PASS

Khôi phục starter kit tại commit `1fb75606d12e016463fbc63de704967c5b2bf9d5` với Python 3.12.13. Có 42 test đạt ở R0.1. Hybrid P5 và PID Water trả action hợp lệ trên hai topology thật. Generator loại 10 seed có zone nhỏ hơn 20 m². Seed dự phòng được chọn trước khi xem điểm và 56 kịch bản D2–D4 đã được sinh, kiểm checksum. Kiểm tra constructor và action đầu tiên của notebook đạt ở local. [Môi trường](r0_1/runtime_manifest.json) · [Split và kịch bản](r0_2/report.md) · [Giao diện policy](r0_3/run_contract.md)

## R1 — Phân tích ca P5 yếu · Hoàn tất

Đối chiếu 15 trace đầy đủ trên bảy ca ưu tiên. Trên ba ca Phoenix có đối chứng, P5 vừa nóng ngoài band nhiều hơn vừa có loss năng lượng cao hơn PID Water. Trên seed 502 và 504, tiện nghi chiếm khoảng 71% phần điểm P5 kém hơn. Ở ca Minneapolis `building_train_7`, P5 thắng PID Water **0,09896 so với 0,11315**. Fairbanks 1 có loss trong giờ đầu vào lịch comfort cao hơn trung bình cả lượt. Kết quả đưa đến sáu giả thuyết cho R3–R5, gồm nhu cầu lạnh bị pha loãng khi gộp theo AHU, lịch khởi động muộn và hiệu quả lệnh HVAC. [Kiểm kê trace](r1_1/report.md) · [Phân tích reward](r1_2/report.md) · [Giả thuyết](r1_3/hypotheses.md)

## R2 — So sánh và khóa controller nền · Giữ Hybrid P5

Khôi phục 3/3 trace PID Water. Đánh giá PI theo zone và PI có setback. Trên 30 cặp public D0, điểm lần lượt là **0,04311** cho P5, **0,05787** cho PID Water, **0,05815** cho PI và **0,05867** cho PI có setback. Setback qua gate khởi động D0, đồng thời làm điểm toàn lượt cao hơn PI thuần.

| Controller | Trung bình D3 | P90 D3 | Ca xấu nhất D3 |
|---|---:|---:|---:|
| Hybrid P5 | 0,05251 | 0,06254 | 0,06291 |
| PID Water | 0,05780 | 0,11139 | 0,11784 |
| PI theo zone | 0,05676 | 0,11090 | 0,11724 |
| PI theo zone có setback | 0,05676 | 0,11090 | 0,11724 |

D3 gồm 12 cặp đã chọn trước và 48 lượt đủ 8.640 bước. P5 có cả điểm trung bình, P90 và ca xấu nhất thấp nhất nên được khóa ở R2.6. [PI trên D0](r2_3/benchmark.md) · [Setback trên D0](r2_4/benchmark.md) · [So sánh D3](r2_5/benchmark.md) · [Khóa P5](r2_6/locked_base.json)

## R3 — Điều khiển từng zone và phối hợp AHU · STOP ứng viên

Đã xác minh 216 lượt gồm 72 lượt D2, 90 lượt D3 và 54 lượt D4. PI có anti-windup là ứng viên duy nhất qua D2. P theo zone làm điểm tăng 0,037% và được giữ làm đối chứng của PI. Phối hợp sưởi/lạnh giảm 0,40%, damper thích ứng giảm 0,42%, và phương án gộp AHU theo max tốt nhất trong bốn phương án đã chạy với mức giảm 4,37%. Biến thể dùng trọng số công suất dừng ở tiền kiểm.

| Gate của PI có anti-windup | Số ca | Trung bình P5 → PI | Chênh lệch trung bình | Chênh lệch P90 | Kết quả |
|---|---:|---:|---:|---:|---|
| D2 | 8 | 0,052025 → 0,041208 | −20,79% | −23,94% | PASS |
| D3 | 30 | 0,051265 → 0,045664 | −10,92% | +10,00% | STOP |
| D4 | 18 | 0,050134 → 0,039233 | −21,74% | −22,03% | PASS |

P90 D3 tăng từ 0,062618 lên 0,068882, vượt ngưỡng tăng tối đa 5%. Tại Denver, điểm PI trung bình cao hơn P5 8,10%. Trên D4, điểm mất do tiện nghi giảm từ 0,03310 xuống 0,02283, còn tần suất đảo chiều nhanh AHU tăng từ 39,85 lên 64,51 mỗi 1.000 bước-AHU. Điều kiện thay controller yêu cầu qua cả D3 và D4. [Sàng lọc D2](r3_gate/d2_screening.md) · [Gate D3](r3_gate/d3_gate.md) · [Gate D4](r3_gate/d4_progress.md)

## R4 — Lịch vận hành và xu hướng nhiệt · STOP tại D2

Đã xác minh 32 lượt trên tám ca. P5 đạt 0,052025. Không có ứng viên giảm điểm trung bình đến 5%.

| Biến thể | Điểm trung bình | Thay đổi so với P5 | Quan sát |
|---|---:|---:|---|
| Khởi động sớm theo lịch | 0,051290 | −1,41% | P90 điểm phạt khởi động giảm từ 0,18793 xuống 0,18701 |
| Setback ngoài giờ | 0,052026 | +0,0024% | P90 điểm phạt khởi động giữ ở 0,18793 |
| Đón trước xu hướng nhiệt độ | 0,051806 | −0,42% | P90 tần suất đảo chiều nhanh AHU tăng 50,03% |

Lỗi khởi tạo setback trên tòa nhiều AHU đã được sửa trước khi chấm. Cả 8 lượt smoke sau sửa đều đạt. [Gate D2](r4/d2_gate.md) · [Xác minh smoke](r4/smoke_recovery.md)

## R5 — Reset lệnh HVAC · STOP tại D2

Đã xác minh 32 lượt trên tám ca. Reset nhiệt độ gió cấp và reset áp suất gió đều có **0 lần đổi lệnh**, điểm từng ca bằng P5. Reset nhiệt độ nước nóng có **880 lần đổi lệnh** và giảm điểm từ **0,052025 xuống 0,052013**, tương đương **0,023%**. Trên bốn ca nhóm lạnh, điểm giảm **0,053%**. Cả hai mức giảm của biến thể nước nóng đều dưới ngưỡng 5%. R5.4 đóng theo nhánh STOP vì không có thành phần đạt điều kiện ghép. [Gate và telemetry](r5/d2_gate.md)

## R6 — Mô hình nhiệt để chuẩn bị MPC · STOP ngoại tuyến

Kiểm checksum 30 episode P6, tổng 259.200 transition. Mô hình RC dự báo nhiệt độ ở horizon 30 phút thua mốc giữ nguyên nhiệt độ hiện tại trên cả hai fold. MAE **0,8003 K so với 0,3267 K** trên fold tòa nhà và **2,9343 K so với 0,7640 K** trên fold Fairbanks. Gate chặn trước thử nghiệm MPC vòng kín. [Kiểm kê dữ liệu](r6_1/report.md) · [Sai số và quyết định](r6_2/report.md)

## R7 — Residual PPO · STOP tại D3

Khi residual bằng 0, action và reward khớp với P5 qua toàn bộ 8.640 bước ở cả hai ca có 27 và 179 zone. Actor có 1.640 tham số và giới hạn hiệu chỉnh action chuẩn hóa trong ±0,10. Đã huấn luyện 100.000 transition trên ba seed và xác minh tám lượt D3.

| Controller | Trung bình D3 | Thay đổi so với P5 |
|---|---:|---:|
| Hybrid P5 | 0,039172 | |
| PPO seed 11 | 0,038976 | −0,50% |
| PPO seed 23 | 0,038913 | −0,66% |
| PPO seed 47 | 0,039596 | +1,08% |

Pilot trượt yêu cầu cải thiện ít nhất 5% và tính nhất quán giữa ba seed. R7 đóng trước D4. [Kiểm định residual bằng 0](r7_1/results.json) · [Kết quả pilot](r7_4/d3_gate.md)

## R8 — Đánh giá cuối và notebook · Dừng theo yêu cầu

- **R8.1 PASS.** Đã khóa 30 ca từ sáu tòa nhà mới × năm đoạn thời tiết chưa dùng, thuộc bốn trạm đã biết. [Khóa D5](r8_1/report.md)
- **R8.2 dừng ở 15/30 ca.** Hybrid P5 là controller duy nhất chạy D5 vì các ứng viên đã trượt gate. Đã kiểm lại số bước, checksum kết quả và telemetry của 15 ca thuộc ba tòa nhà. Trung bình tạm thời **0,045955**, trung vị **0,043539**, P90 **0,067813** và ca xấu nhất **0,093417**. Đây là thống kê mô tả nửa đầu theo thứ tự chạy. Điểm cuối D5 cần đủ sáu tòa nhà. Hai lượt `building_0761/atlanta_7` và `building_0761/denver_4` đang chạy khi dừng, chưa có biên nhận hợp lệ. Manifest chạy D5 (ngoài kho, `experiments/research-iteration-2/r8-d5-final/d5/manifest.json`) · Nhật ký D5 (ngoài kho, `experiments/research-iteration-2/r8-d5-final/d5/events.jsonl`)
- **R8.3 chưa kiểm định notebook cuối.** Bản diễn tập P5 khớp 17.280 action offline. Ước tính theo kế hoạch dùng tổng thời gian D5 tuần tự, cộng 10% dự phòng và chi phí replay. Với chỉ 15 lượt hợp lệ, phần thời gian gồm dự phòng đã là **13,13 giờ**, cao hơn trần 9 giờ. Phép ước tính dùng simulator local. [Kiểm tra và cách tính runtime](r8_3/preparation.md)
- **R8.4 chưa có điểm Kaggle đối chứng.** Notebook PID Water đã khớp 17.280 action offline. Điểm Kaggle được ghi nhận vẫn là **0,05893** của bản Hybrid P5 người dùng nộp trước đó. Iteration 2 chưa có lượt nộp mới hay điểm PID Water trên Kaggle để so trên cùng điều kiện. [Kiểm tra notebook PID Water](r8_4/preparation.md) · [Biên nhận Kaggle của P5](../submission/kaggle_result.json)
