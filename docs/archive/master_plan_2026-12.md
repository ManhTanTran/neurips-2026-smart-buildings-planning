# Kế hoạch tổng hợp: đẩy điểm Kaggle từ 0.00941 xuống dưới 0.0090 (12/12/2026 → 15/01/2027)

Plan này gộp `development_plan.md`, `development_plan1.md` và các kết quả đã có trong repo. Nó được thiết kế để **nhiều chat Codex chạy song song**, mỗi chat một nhánh (track) riêng.

## Cập nhật 12/12/2026 (bản chốt; ưu tiên hơn các mục bên dưới)

**Kaggle:**
- **v4 = 0.00953 (đã xác nhận xấu).** Không dùng v4 trong bất kỳ bản gộp nào. v7 chỉ là `v6_preflush`.
- v8 = 0.00944, v9 = 0.00943, v10 PW = 0.00941. Các bản điều chỉnh nhỏ đều bão hòa quanh 0.00941–0.00944.

**Phát hiện chính** (nhánh `feat`, `official_30`, xem `reports/tracks/t5.md`):
- Phạt tiện nghi chưa tới 1% điểm. Điểm gần như toàn bộ là năng lượng và carbon.
- Carbon chiếm khoảng 70% điểm Fairbanks, tức khoảng 29% tổng điểm.
- **Mục tiêu số 1 là gas ở khí hậu lạnh.**

**`fast_6`:** ca thứ 6 là `building_0815/minneapolis_2`. Cấm dùng minneapolis_1, 4, 7 (eval_suite) và minneapolis_7, 8 (D5).

**Ngưỡng RAM:** cần ít nhất 1,5 GB trống cho mỗi lượt chạy. Tổng cộng tối đa 3 tiến trình mô phỏng.

**Trạng thái các track:**

| Track | Trạng thái |
|---|---|
| T0 | Đẩy `v6_preflush` lên `main` ngay, bỏ v4. Sau đó chạy dev 14 cặp và phân rã điểm, gồm cả gas |
| **T1 pulse-coast** | **Ưu tiên 1.** Tiền đề đã được simulator xác nhận: tắt AHU không bị phạt thông gió |
| T2 khởi động theo từng AHU | Ưu tiên 2. Code xong, chờ đo |
| **T7 gas nồi hơi và bình** | **Mới.** Ưu tiên 3, số bản `v17`. Prompt ở `docs/codex_prompts_tracks.md` |
| T5 | Chỉ còn RLS biến thể D, đo theo năng lượng và carbon. Bỏ 4A, 4B, 4C và value-guided preflush |
| T6 | Giai đoạn A xong. Giai đoạn B chạy sau khi có bản gộp |
| T3, T4 | **Dừng**, trần 0%. Đã archive |
| Ridge sửa dự báo | **Dừng**, vì chỉ nhắm vào tiện nghi |

**Quy trình chấm:** Kaggle-first, theo mục đầu của `docs/codex_prompts_tracks.md`. Mỗi track làm phép kiểm tra rẻ trên CPU, đóng gói 1 notebook nền `v6_rule` cộng một lớp, rồi chủ dự án nộp. Kết quả ≤ 0.00939 là có lợi, 0.00940–0.00942 là hòa. `dev_14` chỉ dùng cho 2 bài chọn cuối. T6 vẫn chạy trên CPU.

**Thứ tự gộp vào `v20`:** T2 → T7 → T1 → T5, rồi T6 CMA-ES trên `v20`.

**Kỳ vọng:**
- Nếu T1 hoặc T7 thắng: 0.0091–0.0093.
- Nếu cả ba track mới có trần nhỏ: khung HBD đã chạm giới hạn. Khi đó cân nhắc đổi kiến trúc điều khiển, và ghi nhận điều này vào báo cáo môn học.

## 0. Sự thật nền tảng (mọi chat đọc trước)

| Mục | Giá trị |
|---|---|
| Bản tốt nhất Kaggle | `v6_rule` (v3 + làm mát sớm) **0.00941** |
| Bản tham chiếu khác | v3 0.00944 · HBD 0.00953 · v6_ml 0.00941 |
| v4 (tắt AHU 18:55) | Hai plan ghi Kaggle **0.00953**. **Track 0 phải xác minh.** Trong lúc chờ, **không dùng v4 làm nền** |
| Đối thủ hạng 2–12 | 0.00859–0.00865 |
| Hạn chót | Ghép đội 03/01/2027 · nộp cuối 15/01/2027 · chọn 2 bài cuối |
| Tỷ lệ chuyển dev → Kaggle | Kaggle thường chỉ được **khoảng một nửa** mức giảm đo trên dev |
| Tỷ trọng điểm theo khí hậu (`official_30`, nhánh `feat`) | Fairbanks khoảng 41% · Phoenix 19% · Singapore 16% · Atlanta 13% · Denver 10% |

**Bài học đã trả giá:**
1. Thay đổi đánh đổi tiện nghi lấy năng lượng đều thất bại, vì tiện nghi chiếm 60% trọng số.
2. Cổng ML (v6_ml) không hơn quy tắc (v6_rule).
3. Pilot trên 2 kịch bản không dự đoán được Kaggle.
4. CMA-ES trên cửa sổ 4 ngày bị overfit.
5. Phạt tiện nghi tỷ lệ với 1/số người, nên **những bước có ít người là bước nguy hiểm**: sáng sớm và cuối ca.

**Số liệu nhánh `feat/ml-hbd-phase0-7` (0.00664 trên `official_30`) là điểm cục bộ, không so được với điểm Kaggle.** Chỉ so khi đã chấm cùng 14 cặp dev.

## 1. Quy tắc chạy song song (bắt buộc)

- **Mỗi track một git worktree và một nhánh:** `git worktree add ..\wt-<track> -b track/<track> main`. Không track nào sửa `hvac/policies/v1_modular/` trực tiếp. Mỗi track tạo thư mục policy mới, kế thừa bản nền.
- **Bản nền chung:** `v6_preflush`, tức `v6_rule` đã chuyển thành mã trong `hvac/`. Track 0 tạo bản này trước, các track khác chờ commit đó, khoảng nửa ngày. Trong lúc chờ, các track chỉ phân tích hoặc viết code, chưa chấm.
- **Số phiên bản đã cấp sẵn để không đụng nhau:**

| Track | Nội dung | Số bản |
|---|---|---|
| T0 | Nền, xác minh và phân rã điểm | v7 |
| T1 | Pulse-coast | v11 |
| T2 | Khởi động sáng theo từng AHU | v12 |
| T3 | Sàn nhiệt đêm thấp hơn | v13 |
| T4 | Sửa nhận biết phòng trống | v14 |
| T5 | Nhánh `feat` và RLS | v15 |
| T6 | Tập tòa sinh thêm và CMA-ES lượt 3 | v16 |
| Gộp | Bản gộp | v20+ |

- **CPU và RAM dùng chung:** máy 16 GB, **tổng cộng tối đa 3 tiến trình mô phỏng** cho mọi chat.
  - Mỗi track chỉ được 1 worker. Trước khi chạy, kiểm tra RAM trống ít nhất 4 GB, nếu thiếu thì chờ.
  - Tối đa 3 track ở giai đoạn chấm cùng lúc. Các track còn lại làm phần phân tích hoặc viết code.
- **Chỉ track Gộp được ghi vào `hvac/versions.json`, `docs/VERSIONS.md` và nhánh `main`.** Các track khác ghi kết quả vào `reports/tracks/<track>.md` và một tệp `reports/tracks/<track>.json` cùng định dạng với mục trong `versions.json`.
- **Không track nào nộp Kaggle.** Chủ dự án nộp, tối đa 1–2 bài mỗi ngày, theo thứ tự ở mục 4.

## 2. Bộ cổng đánh giá thống nhất

| Tầng | Kịch bản | Mục đích |
|---|---|---|
| `fast_6` | `building_train_8` gồm fairbanks_8, atlanta_1, denver_6, phoenix_4, singapore_7, cộng 1 tòa Minneapolis từ `experiments/occupancy/p2/scenarios/` (**không lấy từ eval_suite OOD**). 1.440 bước, seed 72001 | Loại sớm ý tưởng hỏng. Báo riêng nhóm mùa đông (Fairbanks và Minneapolis) |
| `dev_14` | 14 cặp, 8.640 bước, seed 71004. Kết quả của bản nền lưu sẵn, không chạy lại | Xác nhận, mỗi ứng viên chấm một lần |
| `ood_once` | `eval_suite`, seed 73001 | **Chỉ dùng cho 2 bài cuối**, đúng một lần ở tuần 4 |

**Điều kiện qua dev:**
- trung bình tốt hơn bản nền;
- bootstrap ghép cặp 95% theo tòa nằm hoàn toàn dưới 0, **hoặc** giảm ít nhất 0,5%;
- không khí hậu nào xấu đi quá 0,5%;
- phạt tiện nghi tăng không quá 25% phần tiết kiệm năng lượng cộng carbon. Ứng viên giảm cả hai thì luôn qua điều kiện này.

Điều kiện cứng `+1e-9` của các pilot cũ bị bỏ, thay bằng điều kiện tỷ lệ ở trên.

**Mỗi báo cáo track phải có:** điểm từng khí hậu, ba thành phần điểm, số bước kích hoạt, ms/bước, SHA-256 mã, và câu "có/không đáng nộp".

## 3. Các track

### T0 · Nền, xác minh và phân rã điểm (ưu tiên số 1, bắt đầu ngay)

Prompt chi tiết: `docs/codex_prompt_v7_and_budget.md`, với hai sửa đổi:
1. **Xác minh điểm Kaggle của v4** trong lịch sử nộp (chủ dự án cung cấp nếu cần).
   - Nếu v4 thật sự đạt 0.00953: bỏ phần gộp v4. Bản nền là `v6_preflush`, và tìm nguyên nhân: phạt tiện nghi ở bước 18:55 khi còn ít người.
   - Nếu v4 chưa từng được nộp: giữ phần gộp như trong prompt.
2. **Chạy phân rã điểm trên `v6_preflush`** theo thành phần × khung giờ × khí hậu. Thêm hai mục mà các track khác cần:
   - **(a)** điện quạt và gas tiêu tốn khi AHU chạy ở tải nhỏ (van tối thiểu 10%), để T1 biết trần của mình;
   - **(b)** năng lượng ban đêm và cuối tuần dùng để giữ sàn nhiệt, để T3 biết trần của mình.

**Kết quả cần có:** `v6_preflush` khớp từng byte với notebook, điểm dev, bảng phân rã. Đây là căn cứ để dừng hay đẩy các track khác.

### T1 · Pulse-coast: sưởi hoặc làm mát dồn rồi tắt AHU (đòn bẩy mới, chưa ai thử)

**Giả thuyết.** HBD tối ưu từng bước nên giữ phòng sát mép dải. Kết quả là AHU chạy liên tục ở tải nhỏ, luôn kéo 30% gió ngoài và mở van tối thiểu 10%. Nếu dồn nhiệt (hoặc lạnh) đẩy phòng vào giữa dải, rồi tắt hẳn AHU để phòng trôi 20–45 phút, có thể giảm mạnh tổn thất gió ngoài.

**Rủi ro cần kiểm:**
1. Trong giờ có người, simulator có phạt hoặc ràng buộc thông gió khi tắt AHU không? Đọc `starter-kit` trước khi viết code.
2. Phòng ấm hơn thì mất nhiệt qua tường nhiều hơn. Mức này nhỏ hơn tổn thất gió ngoài theo plan, nhưng cần đo.
3. HBD có thể đã chọn `run = 0` khi có lợi. Kiểm tra lưới hành động trong `dispatch.py`.

**Các bước:**
1. **Phân tích trước, chưa viết policy.** Trên log `fast_6` của `v6_preflush`, đếm số bước AHU chạy tải nhỏ trong giờ có người, và tỷ trọng gas, quạt, máy lạnh của các bước đó. Nếu trần nhỏ hơn 1% tổng điểm thì **dừng track**.
2. **Viết policy `v11_pulse_coast`.**
   - Kích hoạt khi bộ điều phối gốc muốn bật AHU, |OAT − giữa dải| lớn hơn ngưỡng, và áp suất chưa bão hòa.
   - Đích xung là mép dưới + δ_heat (hoặc mép trên − δ_cool). Chọn δ bằng chi phí trung bình mỗi bước của cả chu kỳ bật và tắt, có giới hạn trên. Khi phòng đã vào khoảng đệm, ưu tiên `run = 0` cho đến khi phòng chạm mép + biên an toàn.
   - Giảm δ về 0 khi còn ít người hoặc từ 17:30 trở đi.
3. **Chấm** `fast_6`, rồi `dev_14` nếu qua. Tham số δ và ngưỡng: chọn trên `fast_6`, rồi khóa.

**Kỳ vọng thực tế:** chưa biết. Trong mọi ý tưởng, đây là ý có độ bất định cao nhất và lợi tiềm năng lớn nhất.

### T2 · Khởi động sáng theo từng AHU

**Giả thuyết.** `schedule.py` lấy `gap = max(mọi phòng)`, nên một phòng góc lạnh bật toàn bộ AHU sớm 2–3 giờ.

**Các bước:**
1. Đo trên `fast_6`: mỗi sáng có bao nhiêu AHU bật sớm chỉ vì phòng của AHU khác. Đo gas và quạt trong khung 03:00–giờ làm.
2. **Viết `v12_per_ahu_preheat`.** Tính `lead` và `engaged` riêng cho từng AHU, theo phòng yếu nhất của AHU đó. **Giữ nguyên** công thức lead của CMA. Chỉ đổi phạm vi tính, không đổi tốc độ nâng nhiệt, vì E2 và E2b (khởi động muộn) đã thất bại.
3. **Biến thể b (chỉ chạy nếu a qua):** nạp trước bình nước nóng 20–30 phút trước khi AHU sớm nhất bật, khi OAT < 285 K. Trước đó kiểm tra bình đã ở mức BOOST 350 K từ trước chưa; nếu rồi thì bỏ biến thể này.
4. **Ngoài phạm vi track này:** quỹ đạo Pontryagin, conformal. Chỉ mở khi bảng phân rã của T0 cho thấy khởi động sáng là ô lớn nhất **và** bước 2 qua.

### T3 · Sàn nhiệt đêm và cuối tuần thấp hơn (rẻ, nhanh)

**Giả thuyết.** Giữ tòa trống ở sàn cao suốt đêm −35 °C và cuối tuần 59 giờ là lãng phí. Hạ sàn xuống 274–276 K (vẫn trên 0 °C) sẽ giảm năng lượng.

**Rủi ro.** Sáng thứ Hai phải hồi phục từ nhiệt độ thấp hơn, dễ vào dải trễ. Phải đo cả chi phí khởi động.

**Các bước:**
1. Đọc hằng số sàn đêm hiện tại trong `v1_modular/constants.py`.
2. Quét 3 mức sàn trên `fast_6`, **chú ý ngày đầu tuần**.
3. Chọn mức tốt nhất, chấm `dev_14`.
4. **Không xuống dưới 274 K**, và không đụng câu hỏi luật của thread 765646.

### T4 · Sửa nhận biết phòng trống (rẻ, nhanh)

**Giả thuyết.** `occupancy.py` đặt `day_off = True` khi có người đến sau khi có người đi, làm mất nhận biết phòng trống cả ngày.

**Các bước:**
1. Đếm trên `fast_6` và `dev_14` (dùng log nếu có): mỗi ngày bao nhiêu lần lỗi này kích hoạt, vào giờ nào.
2. **Viết `v14_occ_fix`.** Thay việc khóa cả ngày bằng cách đặt lại trạng thái đi/đến theo từng đoạn. Giữ nguyên ngưỡng nới dải (`OCC_RELEASE_*`) của CMA.
3. **Thêm chốt chuẩn hóa số người:** nếu `num_occupants` không nguyên và ≤ 1, nhân với 125. Đây là chốt rẻ, không phải sửa lỗi đã quan sát.
4. **Ngoài phạm vi:** HMM chia người theo từng phòng; nới `OCC_RELEASE_COLD` lên 6–10 K (đã có tiền lệ thất bại với nới 3 K, phạt tiện nghi bằng 42,6% phần tiết kiệm).

### T5 · Đánh giá nhánh `feat/ml-hbd-phase0-7` và RLS biến thể D

1. Checkout `b2598ab` trong một worktree riêng. Chấm `hbd_value_v3` (hoặc bản tốt nhất của nhánh) trên **cùng 14 cặp dev**, để so trực tiếp với `v6_preflush`.
2. Lấy từng thành phần đã chứng minh ở nhánh đó (AlignedCostModel 4A, AHU liên tục 4B, nước nóng theo nhu cầu 4C, RLS biến thể D) và **ghép riêng từng thứ một** lên `v6_preflush`. Chấm `fast_6` cho mỗi thứ.
3. Thành phần nào qua `fast_6` thì chấm `dev_14`. Đặt tên `v15a`, `v15b`…
4. **Không merge cả nhánh.** Chỉ đưa vào `main` những thành phần đã qua dev.

### T6 · Tập tòa sinh thêm và CMA-ES lượt 3 (bắt đầu tuần 2, chạy nền dài)

1. **Ngay bây giờ (không chiếm CPU lâu):**
   - Sinh 24–32 tòa từ `floor_generator`, seed 1000–1031, không trùng dev, D5 hay OOD 500–599.
   - Kiểm tra phân bố vật liệu và kích thước.
2. **Khi đã chọn được bản gộp tốt nhất (tuần 2–3), chạy CMA-ES:**
   - cửa sổ 7–10 ngày;
   - loại ứng viên có phạt tiện nghi tăng quá 25% phần tiết kiệm ngay lúc train;
   - 6–10 tham số nhạy nhất, gồm tham số của các track đã qua, ví dụ δ của T1;
   - chọn ứng viên bằng trung bình 2 seed.
3. Chấm `dev_14` một lần.

## 4. Lịch và các mốc nộp Kaggle

| Thời điểm | Việc | Nộp Kaggle |
|---|---|---|
| Ngày 1–2 (12–13/12) | T0 xong bản nền và phân rã. T1 bước phân tích, T3 và T4 chạy song song | — |
| Ngày 3–7 | T1, T2, T3, T4 chấm `fast_6` rồi `dev_14`. T5 chấm nhánh `feat` | Mỗi track qua dev và giảm ≥ 0,5% thì nộp **riêng** trên nền `v6_preflush`, để đo hiệu ứng thật |
| Ngày 8–14 | **Gộp lần 1** (`v20`) các track đã qua, theo thứ tự rủi ro thấp trước: T4 → T3 → T2 → T1 → T5. Kiểm tra tương tác từng đôi | Nộp `v20` |
| Ngày 15–24 | T6 CMA-ES lượt 3 trên `v20`. Các track còn dư địa làm vòng 2 | Nộp bản CMA nếu qua |
| 03/01 | Hạn ghép đội | — |
| Ngày 25–33 (trước 15/01) | Đóng băng code. Chạy `ood_once` cho 2 ứng viên. Stress test: NaN, hỏng cảm biến người, thiếu `zone_map`, thời gian dưới 8 ms/bước | Chọn 2 bài cuối: **bản tốt nhất** và **bản an toàn** (ít lớp nhất mà vẫn tốt hơn 0.00941) |

**Ngân sách nộp Kaggle:** ưu tiên bản gộp. Bản lẻ chỉ nộp khi cần biết một lớp có tác dụng thật trên Kaggle hay không.

## 5. Kỳ vọng thực tế

| Track | Kỳ vọng Kaggle (ước đoán, chưa đo) |
|---|---|
| T1 pulse-coast | 0 đến −3%, bất định cao |
| T2 khởi động theo AHU | −0,3 đến −1,5% |
| T3 sàn đêm | 0 đến −1% |
| T4 sửa phòng trống | 0 đến −0,5% |
| T5 các thành phần của nhánh `feat` | 0 đến −1% |
| T6 CMA-ES lượt 3 | −0,3 đến −1% |
| **Gộp, tính cả tương tác** | **khoảng −1,5% đến −4%, tức 0.0090–0.0093** |

Mốc dưới 0.0087 cần T1 hoặc T2 thắng lớn. Đừng lập kế hoạch dựa trên giả định đó.

## 6. Ngoài phạm vi (ghi vào báo cáo môn học như hướng tương lai)

HMM chia người theo từng phòng, ADP hai chiều, quỹ đạo Pontryagin, conformal preheat, AHU liên tục toàn phần, nới dải phòng trống quá 3 K.
