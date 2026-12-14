# Prompt Codex T9: mỗi đêm chọn mức trữ lạnh

Bạn là kỹ sư điều khiển HVAC, làm theo kiểu đo trước, tối ưu sau. Repo ở `.` (Windows, PowerShell). Trả lời và viết báo cáo bằng tiếng Việt UTF-8.

## Câu hỏi cần trả lời

Trên nền `v6_preflush` (Kaggle 0.00941), nếu mỗi đêm policy **tự chọn mức trữ lạnh bằng gió ngoài** cho ngày hôm sau thì điểm có giảm không? Điểm càng thấp càng tốt.

**Cơ chế:** v6 chỉ xả trong 3,5 giờ trước 06:00 và giữ phòng sát trần 297 K trong giờ làm. Nếu đêm mát, hạ phòng xuống thấp hơn bằng gió ngoài sẽ làm nguội tường và sàn. Khối nhiệt này hấp thụ bớt nhiệt ban ngày nên máy lạnh chạy ít hơn. Nếu trữ quá tay, buổi sáng phải sưởi lại.

**Bằng chứng hiện có:**
- T8 (`track/t8`): chỉ xả sớm đêm Chủ nhật đã giảm 0,303% trên 4 ca sàng lọc, simulator thật.
- Mô hình nhiệt rút gọn, **chưa phải simulator thật**: luật cố định xả 11 giờ giảm được nhiều ca nhưng làm ca khác tệ hơn tới 20%. Vì vậy mức trữ phải thay đổi theo đêm. Không lấy con số của mô hình này làm kết quả.

**Ngoài phạm vi:** dùng máy lạnh để trữ lạnh từ đêm (mô hình rút gọn cho thấy điểm tăng ở vùng nóng), xả trong giờ làm, và huấn luyện ML. Track này chỉ lưu dữ liệu cho ML.

## Chạy ở đâu

**Mọi mô phỏng chạy trong notebook Kaggle CPU. Không chạy simulator trên máy này**, vì RAM không đủ. Trên máy chỉ viết mã, kiểm thử bằng dữ liệu giả, đóng gói và phân tích kết quả đã tải về.

Có **hai lần chạy Kaggle**. Sau mỗi lần đóng gói, dừng và chờ chủ dự án gửi lại kết quả.

| Lần | Việc | Kết quả cần |
|---|---|---|
| K1 | Thử nhiều mức trữ lạnh từ cùng một trạng thái, mỗi đêm | Trần thực và bộ dữ liệu |
| K2 | Chấm vòng kín policy đã khóa trên tòa chưa dùng | Quyết định nộp hay dừng |

## Đọc trước

- `hvac/policies/v6_preflush/mixin.py`, `hvac/policies/v1_modular/` (`policy.py`, `observer.py`, `schedule.py`, `dispatch.py`), `hvac/registry.py`
- Nhánh `track/t8`: `hvac/policies/v21_weekend_flush/policy.py`, `research/energy/t8.py`, `research/energy/t8_package.py`. Báo cáo T8 có thể chưa commit, đọc tại `~\.codex\worktrees\t8\neurips-2026-smart-buildings-planning\reports\tracks\t8.md`, chỉ đọc, không sửa
- Nhánh `track/t6-kaggle`: `tools/build_t6_kaggle.py`, `notebooks/t6_v20_kaggle.ipynb`. Dùng lại cách đóng gói, kiểm tra SHA-256, cài thư viện Python 3.12 và checkpoint.

## Quy tắc

- Làm trong worktree riêng, nhánh `track/t9` tạo từ commit `da778c9`. Nếu đã có thì dùng lại. Chỉ lấy từng file cần thiết từ nhánh khác, không gộp cả nhánh.
- Không sửa `starter-kit/`, `v1_modular/`, `v6_preflush/` hay policy của track khác. Không ghi `hvac/versions.json`, `docs/VERSIONS.md`.
- Không dừng tiến trình nào không do bạn tạo, kể cả T6 và T8.
- Không dùng seed 17321, không dùng D5 hay eval_suite.
- Policy chỉ dùng quan sát và metadata được cung cấp, không giữ trạng thái giữa các kịch bản, không đọc thời tiết tương lai, không đối chiếu thời tiết với dữ liệu bên ngoài, không dựng lại lịch người.
- Không đọc hay in `kaggle_api.txt`. Không tự tải lên, chạy notebook hay nộp Kaggle.
- Commit trên `track/t9`, **hỏi trước khi push**.

## Bước 1. Policy có mức trữ lạnh điều khiển được

Tạo `hvac/policies/v22_night_planner/`, kế thừa `V6Policy`. Mỗi đêm trước ngày làm việc, policy theo một trong sáu mức:

| Mức | Nhiệt độ dừng xả | Cửa sổ |
|---|---:|---|
| M0 | Đúng như v6 | Đúng như v6 |
| M1 | 296,0 K | Từ 19:00 |
| M2 | 295,0 K | Từ 19:00 |
| M3 | 294,25 K | Từ 19:00 |
| M4 | 293,0 K | Từ 19:00, dừng xả lúc 05:00 |
| M5 | 292,0 K | Từ 19:00, dừng xả lúc 05:00 |

- M0 phải đi đúng đường mã của v6.
- M1–M5 bỏ chốt `WARM_MARGIN_K` và điều kiện nhiệt độ ngoài trời trung bình 24 giờ, vì việc chọn mức sẽ thay vai trò của chúng.
- Giữ nguyên với mọi mức: tòa phải trống, gió ngoài dưới `comfort[1] − OAT_UPPER_MARGIN_K`, 200 Pa, `FLUSH_DAMPER_MAX`, `DAMPER_FLOOR`.
- Gió ngoài phải mát hơn phòng ít nhất 2,0 K khi còn hơn 3,5 giờ tới 06:00, và 1,0 K sau đó.
- `_outside_air_plan` của v6 dừng cả AHU khi **một** phòng chạm giới hạn lạnh. Giữ cách này, nhưng đếm số bước bị phòng lạnh nhất chặn trong khi trung bình nhóm còn cao hơn giới hạn từ 0,5 K. Số này cho biết có đáng làm riêng từng phòng ở vòng sau không.
- Đổi ngày và cuối tuần dùng `_hours_to_start`. Chú ý sai số giờ giải mã từ float32, xem cách xử lý trong v21.

## Bước 2. Notebook K1: đo trần và tạo dữ liệu

### Cách rẽ nhánh

Kaggle chạy Linux, nên dùng `os.fork()` để so các mức từ **đúng cùng trạng thái**:

1. Chạy quỹ đạo chính bằng M0 (v6), 2.592 bước, seed 72001. Mọi ca bắt đầu lúc 06:00 Chủ nhật.
2. Trước lệnh đầu tiên của 19:00 mỗi đêm trước ngày làm việc, fork lần lượt cho M1–M5. Có sáu đêm: Chủ nhật tới thứ Năm, và Chủ nhật thứ hai.
3. Mỗi nhánh con áp dụng mức của mình tới 06:00, rồi chạy tiếp như M0 tới **06:00 của ngày kế sau đó**, tổng cộng 420 bước. Đoạn cuối đo phần hồi phục.
4. Nhánh con ghi kết quả ra file tạm, đổi tên nguyên tử rồi thoát bằng `os._exit(0)`. Tiến trình chính kiểm tra mã thoát và chạy tiếp.

**Lưu ý kỹ thuật:**
- Chạy bằng tiến trình Python riêng, không fork từ kernel notebook.
- Đặt số luồng Numba, OpenMP, OpenBLAS, MKL bằng 1 trước khi import.
- Trong mỗi tiến trình chính, các nhánh con chạy lần lượt. Số ca chạy song song là số nhỏ hơn giữa số CPU và RAM trống chia 3 GB, ít nhất là 1.

### Kiểm tra bắt buộc ở đầu notebook

- Chạy thử 4 bước để báo lỗi môi trường sớm.
- M0 khớp từng byte lệnh với `v6_preflush` qua 576 bước trên `building_train_8/denver_6`.
- Fork một nhánh M0 ở đêm đầu tiên. Lệnh, điểm và `occupancy_sha` của 420 bước phải trùng quỹ đạo chính.
- Trong mọi đêm, `occupancy_sha` của các nhánh phải trùng nhau.

Sai bất kỳ mục nào thì dừng notebook và ghi lý do.

### Ca dùng cho K1 (12 ca, bốn tòa)

- `building_train_1`: atlanta_2, denver_7
- `building_train_2`: atlanta_3, denver_8, singapore_1
- `building_train_5`: denver_3, fairbanks_5, phoenix_1
- `building_train_7`: atlanta_8, denver_5, fairbanks_7, phoenix_3

`building_train_4` và `building_train_8` **để dành cho K2**. Trừ phép kiểm tra lệnh 576 bước ở trên, không chạy hay xem điểm của chúng trong K1.

### Dữ liệu cần lưu

Một dòng cho mỗi cặp đêm và mức, trong `t9_nights.csv`:
- **Biết trước lúc 19:00, chỉ lấy từ quan sát và bộ nhớ policy:** nhiệt độ ngoài trời 24 giờ qua theo giờ, nhiệt độ phòng trung bình, thấp nhất và cao nhất, ước lượng nhiệt độ khối nhiệt, lượng làm lạnh và sưởi theo lệnh trong ngày vừa qua, thứ trong tuần, số giờ lịch sử, diện tích sàn và chu vi từ `zone_map`.
- **Nhãn:** điểm cộng dồn và Δ so với M0 của cả 420 bước, riêng 288 bước đầu (19:00 tới 19:00) và riêng 132 bước hồi phục; tách tiện nghi, năng lượng, carbon; điện quạt, điện lạnh, gas; số bước xả; nhiệt độ phòng thấp nhất trước 06:00; nhiệt sưởi từ 04:00 tới 09:00.
- **Tương lai, tên cột bắt đầu bằng `sau_`:** nhiệt độ ngoài trời thực của đêm và ngày hôm sau. Chỉ để phân tích, không dùng làm đầu vào.

Lưu checkpoint sau mỗi đêm, giới hạn phiên 8 giờ, chạy tiếp được. Đầu ra: `t9_k1_result.json`, `t9_nights.csv`, `t9_k1_traces.npz` (theo giờ cho bước 3), `t9_k1_checkpoint.zip`.

**Đóng gói xong thì dừng.** Giao `t9_k1_input.zip`, notebook, SHA-256 và hướng dẫn ngắn: tạo Dataset **riêng tư**, gắn vào notebook, chọn CPU, bật Internet, **Save & Run All**, tải đầu ra về. Không đưa token, eval_suite, D5 hay dữ liệu cá nhân vào gói.

## Bước 3. Đọc K1 và quyết định có đi tiếp không

Phân tích trên máy, không chạy simulator. Tính Δ trên cùng các cửa sổ 24 giờ để không đếm trùng đoạn hồi phục giữa hai đêm, và báo riêng phần hồi phục.

Báo ba con số so với M0:
1. **Trần:** mỗi đêm chọn mức tốt nhất sau khi đã biết kết quả.
2. **Mức cố định tốt nhất:** một mức cho mọi đêm.
3. **Chênh lệch giữa hai số trên:** phần lợi mà việc chọn theo đêm có thể thêm vào.

| Kết quả | Việc tiếp theo |
|---|---|
| Trần giảm dưới 0,5% | Dừng, viết báo cáo |
| Mức cố định lấy được ít nhất 80% trần | Bỏ bộ lập kế hoạch, đưa mức cố định vào K2 |
| Còn lại | Làm Bước 4 |

Trần tính theo từng đêm từ quỹ đạo v6, nên có thể khác kết quả vòng kín nhiều đêm. Ghi rõ điều này.

## Bước 4. Bộ lập kế hoạch

Lúc 19:00 trước ngày làm việc, policy mô phỏng nhanh M0–M5 bằng mô hình nhiệt nhỏ rồi chọn một mức:

- **Mô hình:** ba nút cho cả tòa: không khí, vách cùng mặt trong vỏ, sàn cùng nội thất. Tham số đầu lấy từ diện tích sàn, chu vi trong metadata và giá trị vật liệu trung bình của các tòa train.
- **Hiệu chỉnh trong lượt chạy:** chỉ hai hệ số, truyền nhiệt vỏ và nhiệt dung, giới hạn trong 0,5–2 lần giá trị đầu. Ước lượng từ các giờ ban đêm khi AHU tắt. Thiếu dữ liệu thì giữ giá trị đầu. RLS theo từng phòng từng thất bại, nên không làm lại.
- **Dự báo thời tiết:** lấy đường nhiệt độ 24 giờ vừa qua, dịch theo chênh lệch trung bình ba giờ gần nhất so với cùng giờ hôm trước.
- **Chi phí:** điện quạt, điện lạnh và sưởi với trọng số điểm thật theo giờ, cộng phạt tiện nghi. Lấy công thức giá và carbon từ mã reward công khai.
- **Chọn thận trọng:** chỉ bỏ M0 khi mức lợi dự báo vượt ngưỡng `tau`. Nếu hai mức gần bằng nhau thì chọn mức ấm hơn.
- **Phanh an toàn:** nếu sáng hôm sau phải sưởi đáng kể sau một đêm đã trữ lạnh, cấm mức đó và mức lạnh hơn trong ba đêm kế tiếp.
- **Dự phòng về M0** khi có dưới 24 giờ lịch sử, cảm biến lỗi, mô hình cho giá trị không hữu hạn, hoặc có lỗi bất kỳ. Đếm số lần dùng dự phòng.

Dùng `t9_nights.csv` để chọn `tau` và một tham số rủi ro lạnh, tổng cộng **không quá hai tham số**. Kiểm tra chéo bằng cách bỏ ra từng tòa: chọn trên ba tòa, đo trên tòa còn lại.

Báo tỷ lệ phần trăm của trần mà bộ lập kế hoạch đạt được trên tòa bỏ ra, số đêm chọn sai làm điểm tăng, đêm tệ nhất, và so với mức cố định tốt nhất chọn theo cùng cách.

**Chỉ dùng bộ lập kế hoạch nếu nó tốt hơn mức cố định trên phần kiểm tra chéo.** Nếu không, ứng viên là mức cố định. Nếu mức cố định cũng không giảm điểm thì dừng.

Khóa SHA-256 của mã và tham số trước khi sang K2.

## Bước 5. Notebook K2: xác nhận vòng kín

- Chạy v6 và ứng viên đã khóa, thêm mức cố định tốt nhất nếu ứng viên là bộ lập kế hoạch. Seed 72001, 2.592 bước.
- **Chín ca:** `building_train_4`: atlanta_5, denver_2, fairbanks_4, phoenix_8, singapore_3; `building_train_8`: atlanta_1, denver_6, fairbanks_8, phoenix_4.
- Trong notebook, kiểm tra M0 khớp v6 như ở K1. Lưu quan sát và lệnh của ứng viên trên một ca có trữ lạnh để đối chiếu bài nộp sau này.
- Không sửa tham số sau khi xem điểm K2.

**Đạt khi đủ cả bốn điều kiện:**
1. Điểm trung bình giảm ít nhất 0,5%.
2. Không ca nào tăng quá 0,5%.
3. Phạt tiện nghi tăng không quá 25% phần tiết kiệm năng lượng và carbon.
4. Ít nhất ba ca giảm từ 0,2% trở lên, để kết quả không chỉ đến từ một ca.

Nếu bộ lập kế hoạch đạt nhưng không tốt hơn mức cố định, chọn mức cố định vì đơn giản hơn.

Đóng gói xong K2 thì dừng và chờ kết quả như K1.

## Bước 6. Đóng gói bài nộp, chỉ khi K2 đạt

- Tạo `kaggle_submission/v22_night_planner.ipynb` từ `v6_rule` cộng đúng lớp này, theo cách của `t8_package.py`.
- Phát lại quan sát đã lưu từ K2: lệnh notebook khớp từng byte với policy. Việc này không cần simulator.
- Ngoài thư viện chuẩn chỉ import `numpy` và `kaggle_evaluation`.
- Thời gian trung bình tối đa 8 ms/bước, riêng bước lập kế hoạch tối đa 200 ms. Không có bước dùng lệnh dự phòng do lỗi.
- Ghi SHA-256, nguồn và giấy phép Apache-2.0 của HBD.
- **Dừng và chờ chủ dự án nộp.** So với v6 (0.00941): ≤ 0.00939 là có lợi, 0.00940–0.00942 là hòa, ≥ 0.00943 là loại.

## Sản phẩm

- `reports/tracks/t9.md` và `reports/tracks/t9.json`. Mở đầu bằng kết luận: đi tiếp hay dừng, trần, mức đạt được, số ca.
- `t9_nights.csv` kèm mô tả cột, để dùng cho ML sau này.
- Một đoạn trả lời: **có đáng học ML không?** Dựa trên phần trần mà bộ lập kế hoạch còn bỏ lại và số đêm độc lập đang có.
- Nêu rõ phần chưa kiểm tra được. Tập này **không có Minneapolis**, và K1, K2 chỉ dùng một seed người.
