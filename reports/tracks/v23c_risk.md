# v23c_risk · Dự báo phòng quá nóng đầu giờ

**Dừng cấu hình hiện tại, giữ v23c làm đối chứng.** T6 train giảm 0,01814% nhưng khoảng bootstrap chứa 0, ba cặp vi phạm điều kiện tiện nghi và 78,7% mức giảm đến từ Denver. Chưa chấm dev_14. Không quy đổi kết quả này thành mức tăng public. Mốc public 0,00936 của g01-02 lấy từ báo cáo T6.

## Kết quả Kaggle CPU ngày 14/12/2026

[Notebook riêng tư](https://www.kaggle.com/code/tantranmanh/v23c-risk-cpu) đã hoàn tất screen rồi confirm. Sàng 4 cặp từ 0,014801462 xuống 0,014801354 (−0,00073%). Các cặp này được dùng lại trong 20 cặp train, không cộng hai lần. 16 cặp còn lại giảm 0,02259% và vẫn gồm seed khác của các tòa đã sàng.

| Trung bình đều 20 cặp | v23c | v23c_risk | Δ ứng viên − nền |
|---|---:|---:|---:|
| Điểm cả lượt | 0,0145642243 | 0,0145615820 | −0,0000026424 |
| Năng lượng | 0,0062493487 | 0,0062470914 | −0,0000022573 |
| Carbon | 0,0079043953 | 0,0079040660 | −0,0000003293 |
| Tiện nghi | 0,0004104803 | 0,0004104246 | −0,0000000558 |
| Giây mỗi lượt | 386,81 | 389,73 | +2,92 |
| Giây cho policy | 6,21 | 6,35 | +0,15 |

Thắng 7, hòa 8, thua 5. Khoảng 95% cho Δ ghép theo 10 tòa là [−0,000007044, +0,000000189]. Bỏ 1007/denver_3 còn −0,000000626 (−0,00413%). Cặp xấu nhất 1010/phoenix_3 seed 73002 tăng 0,000001811 (+0,02345%). Thời gian tổng cộng của các lượt khoảng 4,31 giờ. Cả hai nhánh đều ghi chẩn đoán nên chênh thời gian chưa đo toàn bộ chi phí so với v23c thuần.

| Tòa và dải thời tiết | Δ trung bình hai seed (%) | Số mẫu dương theo lịch ở mốc 30 phút | PR-AUC nhiệt độ → rủi ro |
|---|---:|---:|---:|
| 1005/singapore_1 | +0,00733 | 4 | 0,008 → 0,008 |
| 1007/denver_3 | −0,22221 | 25 | 0,539 → 0,540 |
| 1008/fairbanks_2 | 0 | 0 | — |
| 1010/phoenix_3 | +0,01225 | 18 | 0,110 → 0,108 |
| 1011/singapore_3 | −0,00915 | 60 | 0,379 → 0,385 |
| 1012/atlanta_3 | +0,00048 | 29 | 0,181 → 0,184 |
| 1014/fairbanks_1 | 0 | 0 | — |
| 1015/minneapolis_2 | 0 | 22 | 0,203 → 0,232 |
| 1017/phoenix_4 | −0,05357 | 253 | 0,840 → 0,853 |
| 1021/fairbanks_2 | 0 | 19 | 0,082 → 0,082 |

Theo trọng số T6 chuẩn hóa lại bằng v23c, điểm giảm từ 0,0145642243 xuống 0,0145595490 (−0,03210%). Vi phạm tiện nghi ở 1010 seed 73001 và 1005 cả hai seed, loss sau phạt 0,0163808865. Không có bộ biên nhận v20/g01-02 để tái lập trọng số lịch sử.

## Phân loại và giá trị điều khiển

Mỗi ô so **nhiệt độ → rủi ro** ở cùng ngưỡng. Gộp theo mẫu phòng và buổi sáng của nền, hai seed cùng tòa có thể tương quan. Mỗi mốc có 430/5.860 mẫu dương theo lịch (7,34%) và 985/5.660 tại bước đầu có người toàn tòa (17,40%). Các mốc 60/30/15 phút tính tới lịch. Bước có người đầu tiên dao động từ trước đến sau lịch 5 phút trong các mẫu ghép được. [CSV theo từng tòa, hai nhãn, ba mốc và hai phương pháp](v23c_risk_detector.csv) gộp hai seed, ZIP còn giữ riêng từng seed.

| Nhãn, phút | Precision % | Recall % | PR-AUC % | Bỏ sót K·phút % | Báo giả |
|---|---:|---:|---:|---:|---:|
| Lịch 60 | 13,49 → 13,60 | 83,49 → 80,93 | 42,60 → 41,73 | 9,68 → 10,27 | 2303 → 2211 |
| Lịch 30 | 13,78 → 13,52 | 83,02 → 79,77 | 54,55 → 55,00 | 9,84 → 10,39 | 2233 → 2194 |
| Lịch 15 | 14,65 → 17,05 | 77,91 → 75,12 | 57,09 → 57,81 | 11,07 → 12,51 | 1951 → 1571 |
| Có người 60 | 37,00 → 38,37 | 100 → 99,70 | 78,24 → 78,14 | 0 → 0,002 | 1677 → 1577 |
| Có người 30 | 38,03 → 38,75 | 100 → 99,80 | 77,58 → 77,20 | 0 → 0,001 | 1605 → 1554 |
| Có người 15 | 42,87 → 47,15 | 99,49 → 90,66 | 82,52 → 83,04 | 0,009 → 0,72 | 1306 → 1001 |

Bộ phát hiện giảm báo giả nhưng tăng phần K·phút bị bỏ sót ở cả sáu phép so. Tại 1005, mốc 30 phút cảnh báo cả 550 mẫu trong khi chỉ 4 dương, điểm xấu cả hai seed. Denver giảm điểm nhiều nhất dù recall theo lịch ở 30 phút chỉ 4%, bỏ sót 99,99% K·phút. Hiệu quả điều khiển chưa chứng minh lợi ích riêng của xếp hạng. Chưa có nhánh điều khiển chỉ theo nhiệt độ.

Trong 1.543 bước khởi động có 9.662 lượt cảnh báo phòng, 5.869 lượt còn dư địa và đã chỉnh. Lệnh đổi ở 799 lượt AHU, bao gồm 220 lượt đổi thông số chung. Có 103 lượt phòng ngoài nhóm đổi damper hoặc coil. Ở 15 phút, lịch thường đã chạm đích nên giảm báo giả tại mốc này ít có giá trị điều khiển trực tiếp.

Khung 06–10h chiếm 79,68% phạt tiện nghi nền. Riêng 1014 và 1015 chiếm 99,15% phần này, đều mở cửa sổ nhưng không có cảnh báo trong cửa sổ ở cả hai seed. 1014 không có mẫu quá nóng theo lịch, 1015 có 22 mẫu dương bị bỏ sót ở 30 phút. Không thể quy toàn bộ phạt tiện nghi cho quá nóng. Δ điểm 06–10h là −0,000000444, phần còn lại −0,000002198 khi chia cùng tổng số bước. Phần lớn tiết kiệm nằm ngoài khung sáng và đến từ năng lượng. Nếu nghiên cứu tiếp, cần tách phạt nóng và lạnh ở hai tòa này trước khi thay ngưỡng.

## Kiểm tra kết quả

ZIP trong worktree tại `experiments/energy/v23c_risk/v23c_risk.zip`, SHA-256 `03e8366542c8c4ac5b71207220a6b87ccf35f7fc40a86b271cc951cf816edda6`. Đã kiểm tra CRC, SHA các CSV trong 40 biên nhận, đúng 20 cặp × 2.016 bước mỗi nhánh, đủ 80.640 bước. Đã so năm trường ghép, tám tham số, tính lại điểm và thành phần từ trace, tái lập bảng ghép và bootstrap. Hai SHA đầu vào được đối chiếu giữa biên nhận, không có quan sát thô để băm lại.

Gói đã gửi `d2d62c81…` khớp plan.json. So với gói cuối `bc268335…` tại 02bdacf, policy, dữ liệu, nhãn, điểm và logic rollout giống nhau. Bản cuối thêm đối chiếu biên nhận T6 tùy chọn và test. Bản gửi đặt backend Agg, chạy screen rồi confirm và dùng cùng đường dẫn starter kit. Hai token khác nhau nên không nạp ZIP cũ trực tiếp vào bản cuối. Muốn chạy dev_14 từ ZIP này, dùng đúng gói đã gửi, đặt STAGE thành dev_14 và bỏ cell gọi confirm cuối.


## Đối chứng và đường gọi

Worktree research/v23c_risk bắt đầu tại 666e739. Theo run_t6_train.py và tune_v16.run_one, lớp con động của hvac:v20 ghi đè đúng tám hằng trong policy.PARAMS. Mỗi instance in và kiểm tra cả tám. Không có biên nhận g01-02 trong worktree. Có thể gắn tệp ứng viên hoặc cả thư mục fit T6 để kiểm tra.

V20 → V6 → PreflushControl → RulePreflush → V3 → CmaConstants → V2 → ModularHbdPolicy. Trong _decide, observer cập nhật trước _targets. PreflushControl gọi V2 rồi HbdSchedule, V2 bật chốt áp suất trong giờ tiện nghi, preflush chỉ xét khi lịch chưa khởi động. Risk nhận kết quả sau các lớp trên. HbdDispatch tối ưu chung theo AHU. Không đổi observer, quy tắc lead, lịch, margin, preflush, chốt v2 hay registry. Không dùng RLS. Cờ Risk.enabled mặc định tắt.

## Dự báo và điều khiển

- Với m phút còn lại trong giờ cuối trước lịch, lấy khoảng cách có dấu g = T − cận trên tiện nghi. Điểm bằng g + (xu hướng + 0,02 × chênh ngoài–trong) × m/60 + 0,5 × lịch sử. Xu hướng là thay đổi 15 phút chặn ở ±0,5 K, chênh ngoài–trong chặn ở ±15 K. Thiếu xu hướng hoặc ngoài trời thì bỏ thành phần đó. Thiếu nhiệt kế hiện tại thì không cảnh báo. Lịch sử ban đầu bằng 0, cập nhật 60% giá trị cũ và 40% đỉnh g chặn ở ±1 K sau sáu quan sát đầu giờ liên tiếp hợp lệ theo zone. Ở nhánh điều khiển lịch sử phản ánh chính các sáng đã can thiệp.
- Nhãn ngoại tuyến chỉ từ v23c. Dùng nhiệt kế policy nhìn thấy, có thể trễ một bước so với trạng thái vật lý. Nhãn lịch dương khi bất kỳ mẫu nào trong sáu bước đầu tiện nghi vượt cận. Nhãn riêng tại bước đầu có tổng người dương trong ngày có lịch lấy một mẫu. Loại dự báo từ bước đã có người trở đi cho nhãn thứ hai. Ngày có người được xác định trong phần trace có sẵn. Không gán số người cho phòng. Không chuyển phản hồi chấm điểm vào policy.
- So điểm tổng hợp với g ở 60, 30 và 15 phút, cùng ngưỡng 0,25 K. Mỗi tòa, seed, mốc và nhãn có n, prevalence, precision, recall, average precision (PR-AUC dạng bậc thang), số báo giả, FPR, K·phút bỏ sót và tỷ lệ. Thiếu hai lớp thì PR-AUC trống. Loại cửa sổ thiếu mẫu, không nội suy. Không có dữ liệu thì kiểm tra cờ tiện nghi, đồng hồ, số bước và cảm biến trước khi điều chỉnh.
- Chỉ khi engaged và ngoài giờ tiện nghi mới giảm mục tiêu nóng của phòng báo động 20% khoảng còn lại tới cận đã trừ margin, tối đa 0,15 K. Các trị số này là lựa chọn thử nghiệm cố định trước sàng. Lịch dành ba bước dự trữ nên tại 15 phút thường không còn dư địa. Nếu phương án nền cùng trạng thái tắt AHU thì giữ nguyên lệnh. Không đổi mục tiêu phòng khác. Điểm đặt chung, van gió và coil vẫn có thể đổi. So lệnh bằng HbdDispatch thuần cùng trạng thái trước khi qua dispatch thực. Đây là đối chiếu từng bước, hai rollout có thể khác trạng thái sau can thiệp.
- Đọc startup → alerts → eligible → blocked_off / treated → changed_ahu_steps. Xem shared_setpoint_steps, other_zone_changes và ahu.csv để nhận diện ảnh hưởng chéo. Nếu xếp hạng tốt nhưng điểm xấu, kiểm tra Δ tiện nghi so với Δ năng lượng và carbon, phần 06–10h và phần còn lại. Hai phần này đều chia cho toàn bộ số bước để cộng lại được chi phí cả lượt.

## Chạy và tiếp tục

Từ gốc worktree, dùng Python 3.11 trở lên với NumPy, pandas, PyYAML, scikit-learn. Đóng gói dùng thư viện chuẩn. Module t6.py trích các định nghĩa cần thiết từ mã T6 để tránh nhập msvcrt trên Linux.

~~~powershell
$env:PYTHONUTF8=1
python -m unittest research.energy.v23c_risk.test_v23c_risk
python -m research.energy.v23c_risk.build
~~~

Mở notebooks/v23c_risk.ipynb trên Kaggle CPU, bật Internet và Run All. Notebook chứa mã policy, test, mã dựng ca, manifest và runner. Tải starter kit 1fb75606d12e016463fbc63de704967c5b2bf9d5 và dùng uv sync --frozen với Python 3.12.13. Không cần checkout dự án trên Kaggle.

| STAGE | Phạm vi | Trạng thái |
|---|---|---|
| smoke | 1010/phoenix_3, 73001, đủ 2.016 bước mỗi nhánh | Đã gồm trong sàng |
| screen | 1010/phoenix_3, 1011/singapore_3, 1012/atlanta_3, 1015/minneapolis_2, 73001 | Đã chấm |
| confirm | 10 ca theo training_set T6 gồm 1014/fairbanks_1, 73001 và 73002, 2.016 bước | Đã chấm |
| dev_14 | 14 ca split v2 riêng, 71004, 8.640 bước | Chờ dữ liệu và ngân sách |

- LIMIT giới hạn số lượt mới, 0 chạy hết. Để đo riêng nền trước khi cân nhắc điều khiển có thể chạy screen với LIMIT bằng 4 từ thư mục mới. Trong cùng phiên giữ nguyên thư mục kết quả. Sang phiên khác, gắn v23c_risk.zip trước và trỏ RESUME tới tệp đó. Chạy lại cùng STAGE tới khi complete bằng true, sau đó chuyển giai đoạn. Dùng lại các lượt trùng khớp, không rút ngắn ca. Chỉ tiếp tục ở ranh giới lượt hoàn tất. Nếu phiên bị ngắt đột ngột trước khi đóng ZIP, cần lấy thư mục kết quả đã ghi. Đổi mã phải dùng thư mục mới.
- RECEIPT tùy chọn trỏ tới candidates/g01-02.json. T6_ROOT tùy chọn chứa candidates và train/{base,g01-02}. Khi đủ confirm, kiểm tra từng cặp và SHA hành động g01-02 trước khi tính t6_original_weights. Nếu không có biên nhận chỉ báo t6_v23c_weights theo quy tắc mùa đông đóng góp 40% trên nền v23c mới, chưa tái lập trọng số tuyệt đối từ nền v20 lịch sử. Xem score riêng với loss có phạt T6.
- DEV_ROOT chứa configs/research_iteration_2/splits-v2.yaml và experiments/research-iteration-2/scenario-preflight-v1 gồm biên nhận nhóm và scenarios. Kiểm tra SHA trước khi chuyển đường dẫn GIN sang thư mục tạm. Thiếu dữ liệu thì dừng riêng giai đoạn này.
- ZIP có plan.json, v23c_risk.log, JSON từng giai đoạn, CSV detector và pairs, từng ca có trace.csv, ahu.csv, receipt.json và labels.csv của nền. Kiểm tra case, seed, steps, initial_sha và occupancy_sha. Tính abs(mean(reward)) từng lượt, trung bình đều, Δ ứng viên trừ nền, % theo tỷ số hai trung bình. selected đánh dấu bốn cặp sàng. outside_screen vẫn là train và có thể chứa seed khác của cùng tòa. Báo số thắng, cặp xấu nhất, bỏ tòa có Δ trung bình tốt nhất và bootstrap 95% theo tòa với 5.000 lần khi có ít nhất bốn tòa. So cả seconds và policy_seconds, có chi phí ghi chẩn đoán và đối chiếu AHU.
- Chỉ xem xét giữ nếu giảm điểm cả lượt, kết quả không lệ thuộc một tòa, rủi ro từng ca và thời gian tính chấp nhận được, sau đó kiểm tra độc lập trên dev. Nếu không có kích hoạt thì kiểm tra đường gọi trước khi tune. Nếu chỉ cải thiện phát hiện thì đánh giá lại chi phí can thiệp riêng.

## Xác minh cục bộ

Đã kiểm tra cấu trúc nbformat, biên dịch các cell và mã nhúng, giải nén độc lập, nhập evaluator và các hàm tạo kịch bản từ mã starter kit đúng commit, kiểm tra SHA đầu vào thời tiết và danh sách 10 ca. Dùng môi trường sạch Windows Python 3.12.13 theo uv.lock. Kiểm thử giả gồm lệnh tắt can thiệp, reset, thiếu cảm biến, phòng nóng trống, đảo zone, AHU chung, nhãn đến hạn, toàn âm, ghép sai nguồn, tiếp tục lô, hỏng CSV và trọng số từ biên nhận giả. Máy local không chạy simulator. Các phép mô phỏng ở trên chạy trên Kaggle CPU.
