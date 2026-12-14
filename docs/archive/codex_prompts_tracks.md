# Prompt Codex cho các track T1–T6

Mỗi track mở **một chat Codex riêng**. Dán **phần chung** rồi đến **phần của track** đó. T0 dùng `docs/codex_prompt_v7_and_budget.md`, có sửa theo mục 3 của `docs/master_plan_2026-12.md`.

---

## QUY TRÌNH KAGGLE-FIRST (12/12/2026, ưu tiên hơn mọi chỗ nhắc `fast_6`/`dev_14` bên dưới)

Áp dụng cho T1, T2, T5, T7. **T6 không áp dụng:** CMA-ES vẫn chạy trên CPU và chỉ nộp bản thắng.

1. **Bản nền là `v6_rule`, Kaggle 0.00941.** Dùng `hvac/policies/v6_preflush/` nếu đã có trên `main`. Nếu chưa, dùng mã của `kaggle_submission/v6_rule.ipynb`. **Không dùng v4**, vì Kaggle chấm 0.00953.
2. **Đo trần chỉ bằng cách đọc mã và đọc log đã có**, không chạy mô phỏng mới. Nếu trần nhỏ hơn ngưỡng của track thì dừng như cũ.
3. **Kiểm tra rẻ trên CPU:** 1 tiến trình, tối đa khoảng 10 phút, chờ khi RAM trống dưới 1,5 GB.
   - Khi tắt tính năng, lệnh khớp từng byte với bản nền qua ít nhất 576 bước.
   - Chạy 1 ca mùa đông (`building_train_8/fairbanks_8` hoặc `building_0815/minneapolis_2`), 288–576 bước, seed 72001. Nếu lớp chỉ nhắm vào làm mát thì thêm 1 ca nóng (`phoenix_4`).
   - Báo:
     - số bước lớp mới kích hoạt (**bằng 0 thì dừng**);
     - Δ điểm và Δ ba thành phần so với nền trên cùng ca;
     - phạt tiện nghi (**dừng nếu tăng quá 25% phần tiết kiệm**);
     - ms/bước (≤ 8 ms);
     - không có bước nào dùng lệnh dự phòng do lỗi.
4. **Đóng gói 1 notebook**, tối đa 2 nếu có hai cấu hình khác nhau về bản chất, đặt ở `kaggle_submission/<version>.ipynb`.
   - Nền là `v6_rule` cộng **đúng một lớp**.
   - Chọn cấu hình bằng lý luận vật lý và phép kiểm tra rẻ. **Không quét tham số bằng Kaggle.**
   - Dùng `tools/build_notebook.py`.
   - Lệnh khớp từng byte với policy qua 2.016 bước.
   - Ngoài thư viện chuẩn chỉ import `numpy` và `kaggle_evaluation`.
   - Có ghi nguồn và giấy phép Apache-2.0 của HBD.
   - Ghi SHA-256 vào báo cáo.
5. **Dừng và chờ chủ dự án nộp.** Không tự nộp. Báo cáo ghi:
   - tên notebook và SHA-256;
   - kỳ vọng định tính;
   - **quy tắc đọc điểm:**
     - ≤ 0.00939: có lợi, giữ để gộp;
     - 0.00940–0.00942: hòa, coi như không tác dụng;
     - ≥ 0.00943: loại.
6. **Khi chủ dự án báo điểm,** ghi vào `reports/tracks/<track>.json` (trường `kaggle.public`) và chốt quyết định.
7. **`dev_14` không còn bắt buộc.** Chỉ chạy khi chủ dự án yêu cầu, thường cho 2 bài chọn cuối.

---

## PHẦN CHUNG (dán đầu mọi chat)

Bạn là kỹ sư điều khiển HVAC làm theo kiểu đo trước, tối ưu sau. Repo ở `.` (Windows, PowerShell). Trả lời và viết báo cáo bằng tiếng Việt UTF-8.

**Đọc trước:**
- `docs/master_plan_2026-12.md`, đặc biệt mục 0–2: sự thật nền, quy tắc chạy song song, bộ cổng đánh giá;
- `AGENTS.md`;
- `hvac/policies/v1_modular/` và `hvac/versions.json`.

**Quy tắc chạy song song:**
- Làm trong worktree riêng: `git worktree add ..\wt-<track> -b track/<track> main`. Nếu đã có thì dùng lại.
- Bản nền là **`v6_preflush`** do T0 tạo. Nếu chưa có trên `main`, chỉ làm phần phân tích và viết code, **chưa chấm**. Kiểm tra lại sau mỗi lần `git fetch`.
- Chỉ tạo thư mục policy với **số phiên bản được cấp** cho track. Không sửa `v1_modular/` hay policy của track khác. Nếu buộc phải đưa một hằng số ra ngoài để tham số hóa, giá trị mặc định phải giữ lệnh khớp từng byte, và ghi rõ trong báo cáo.
- **Không ghi** vào `hvac/versions.json`, `docs/VERSIONS.md`, và không commit lên `main`. Kết quả ghi vào `reports/tracks/<track>.md` và `reports/tracks/<track>.json` (cùng khóa như một mục trong `versions.json`). Commit lên nhánh `track/<track>` và push nhánh đó. Không `--force`.
- **CPU và RAM dùng chung với các chat khác:**
  - tối đa **1** tiến trình mô phỏng cho track này;
  - trước mỗi lượt, kiểm tra RAM trống ≥ 4 GB, nếu thiếu thì chờ;
  - lượt nào dự kiến chạy quá 2 phút thì chạy nền, có khôi phục khi bị ngắt.
- Python: `..\.venv-r2\Scripts\python.exe -X utf8 -m ...`, chạy từ gốc worktree. Nếu worktree khác thư mục, sửa đường dẫn `.venv-r2` cho đúng.

**Bộ cổng đánh giá:**
- **`fast_6`:**
  - `building_train_8`: fairbanks_8, atlanta_1, denver_6, phoenix_4, singapore_7;
  - 1 tòa Minneapolis lấy từ `experiments/occupancy/p2/scenarios/`, **không lấy từ eval_suite**;
  - 1.440 bước, seed 72001.
- **`dev_14`:**
  - 14 cặp, 8.640 bước, seed 71004, **mỗi ứng viên chấm một lần**;
  - so ghép cặp với kết quả dev đã lưu của `v6_preflush`, kiểm tra provenance.
- **Qua dev khi đủ cả bốn điều kiện:**
  - trung bình tốt hơn nền;
  - bootstrap 95% theo tòa nằm hoàn toàn dưới 0, **hoặc** giảm ≥ 0,5%;
  - không khí hậu nào xấu đi quá 0,5%;
  - phạt tiện nghi tăng không quá 25% phần tiết kiệm năng lượng cộng carbon.
- **Khóa ứng viên** (SHA-256 mã và tham số) trước khi chấm dev. Không chọn lại sau khi đã xem điểm dev.

**Ràng buộc:**
- Không nộp Kaggle. Không đọc hay in `kaggle_api.txt`. Không sửa `starter-kit/`. Không dùng seed 17321. Không chấm D5 hay eval_suite OOD.
- Policy chỉ dùng quan sát và metadata của lượt hiện tại. Không giữ trạng thái giữa các kịch bản. Không so thời tiết với dữ liệu ngoài. Không tái tạo lịch người. Không hạ phòng dưới 274 K.
- Policy chỉ dùng `numpy`, và mỗi bước dưới 8 ms.
- **Báo cáo trung thực:** nêu cỡ mẫu, khoảng bootstrap, và nói rõ khi mức chênh nằm trong sai số.

**Báo cáo bắt buộc** (`reports/tracks/<track>.md`):
- giả thuyết;
- kết quả phân tích trần;
- điểm `fast_6` và `dev_14` theo từng khí hậu và ba thành phần;
- số bước kích hoạt, ms/bước, SHA-256;
- quyết định: **qua / loại / dừng ở phân tích**, và "có đáng nộp riêng hay không".

**Nếu qua dev,** tạo notebook bằng `tools/build_notebook.py` vào `kaggle_submission/<version>.ipynb`. Lệnh phải khớp từng byte qua 2.016 bước, và notebook ghi nguồn cùng giấy phép Apache-2.0 của HBD.

---

## T1 · Pulse-coast (số bản: `v11`)

**Giả thuyết.** HBD tối ưu từng bước 5 phút nên giữ phòng sát mép dải. Khi đó AHU chạy liên tục ở tải nhỏ, luôn lấy ít nhất 30% gió ngoài và mở van tối thiểu 10%, nên phần lớn năng lượng đi vào sưởi hoặc làm mát gió ngoài. Dồn nhiệt hoặc lạnh để đưa phòng vào sâu trong dải, rồi tắt AHU cho phòng trôi 20–45 phút, có thể giảm tổn thất đó.

**Bước 1. Kiểm tra tiền đề (đọc mã, không chạy mô phỏng):**
1. Đọc simulator trong `starter-kit`, chỉ đọc. Ghi các trích dẫn dòng mã liên quan vào báo cáo.
   - Có ràng buộc hay phạt thông gió khi tắt AHU trong giờ có người không?
   - Khi `run = 0`: gió ngoài, quạt và van có thực sự về 0 không?
   - Tỷ lệ gió ngoài tối thiểu 30% và van tối thiểu 10% có đúng như giả định không?
2. Đọc `dispatch.py`: lưới hành động của HBD có gồm phương án tắt AHU trong giờ tiện nghi không, và khi nào nó chọn phương án đó.

**Bước 2. Đo trần (log `fast_6` của `v6_preflush`, thêm logger nếu cần):**
- Đếm số bước mỗi AHU chạy ở tải nhỏ trong giờ tiện nghi. Định nghĩa tải nhỏ trong báo cáo, ví dụ phần lớn van ở mức tối thiểu.
- Đo gas, quạt và máy lạnh trong các bước đó, và quy ra điểm.
- **Trần** = điểm năng lượng cộng carbon của các bước đó × phần có thể tránh được khi tắt AHU, ước tính bằng mô hình cân bằng nhiệt của HBD.
- **Nếu trần dưới 1% tổng điểm `fast_6`, dừng và báo.**

**Bước 3. Viết `hvac/policies/v11_pulse_coast/`, kế thừa `v6_preflush`:**
- **Kích hoạt theo từng AHU** khi cả ba điều kiện đúng:
  - bộ điều phối gốc chọn bật AHU;
  - |OAT − giữa dải| > `PULSE_DT_TRIGGER`;
  - áp suất chưa ở nấc cao nhất.
- **Pha xung:**
  - đích là mép dưới + `δ_heat` khi sưởi, hoặc mép trên − `δ_cool` khi làm mát;
  - cách xa mép đối diện ít nhất `BASE_MARGIN`;
  - δ chọn trong một tập nhỏ bằng chi phí trung bình mỗi bước của cả chu kỳ (bật + tắt), số bước trôi ước tính bằng mô hình nhiệt hiện có.
- **Pha trôi:**
  - giữ `run = 0` cho AHU đó cho đến khi một phòng còn cách mép không quá `BASE_MARGIN` + biên an toàn;
  - thoát ngay nếu dự báo một bước cho thấy phòng sẽ ra khỏi dải.
- **Tắt pulse-coast** (δ = 0) khi số người dưới `PULSE_MIN_OCC` hoặc sau 17:30. Phạt tiện nghi tỷ lệ với 1/số người.
- **Khi tắt tính năng**, lệnh phải khớp từng byte với `v6_preflush`.

**Bước 4.** Chọn 4–6 tổ hợp `δ_heat`, `δ_cool`, `PULSE_DT_TRIGGER`, `PULSE_MIN_OCC` trên `fast_6`, báo riêng nhóm mùa đông. Khóa tổ hợp tốt nhất, rồi chấm `dev_14`.

**Báo thêm:** số chu kỳ bật/tắt mỗi AHU mỗi ngày; thời gian trôi trung bình; phạt tiện nghi xảy ra ở pha nào.

---

## T2 · Khởi động sáng theo từng AHU (số bản: `v12`)

**Giả thuyết.** `schedule.py` dùng `gap = max(...)` trên mọi phòng, nên một phòng góc lạnh kéo toàn bộ AHU bật sớm 2–3 giờ.

**Bước 1. Đo (log `fast_6` của `v6_preflush`):**
- Mỗi sáng, ghi thời điểm từng AHU bật và thời điểm AHU đó **thực sự cần** bật, theo phòng yếu nhất của chính nó và công thức lead của CMA.
- Ghi gas, quạt và máy lạnh từ 00:00 đến giờ làm.
- **Trần** = năng lượng của các AHU bật sớm hơn mức cần. **Nếu trần dưới 0,5% thì dừng.**

**Bước 2. Viết `hvac/policies/v12_per_ahu_preheat/`:**
- Tính `lead` và `engaged` riêng cho từng AHU, theo các phòng thuộc AHU đó (dùng bản đồ phòng↔AHU có sẵn trong policy).
- **Giữ nguyên công thức lead và hệ số CMA.** Chỉ đổi phạm vi tính.
- **Không** làm khởi động muộn hơn mức công thức cho phép. E2 và E2b đã thất bại vì vào dải trễ.
- Khi tính năng tắt, lệnh phải khớp từng byte với `v6_preflush`.

**Bước 3.** Chấm `fast_6`. Chỉ báo thêm Fairbanks, Minneapolis và Atlanta vào thứ Hai. Nếu qua thì chấm `dev_14`.

**Bước 4. Biến thể `v12b`, chỉ làm nếu `v12` qua dev:**
- Nạp trước bình nước nóng 20–30 phút trước khi AHU sớm nhất bật, khi OAT < 285 K. AHU vẫn tắt trong lúc nạp.
- Trước đó kiểm tra log: lúc AHU bật, bình đã ở khoảng 350 K chưa. Nếu đã gần 350 K thì bỏ biến thể và ghi lý do.

**Ngoài phạm vi:** quỹ đạo Pontryagin, conformal, mô hình ML dự báo thời gian khởi động.

---

## T3 · Sàn nhiệt đêm và cuối tuần (số bản: `v13`)

**Giả thuyết.** Giữ tòa trống ở sàn hiện tại suốt đêm lạnh và cuối tuần 59 giờ tốn năng lượng. Hạ sàn có thể giảm điểm, với điều kiện sáng hôm sau vẫn vào dải đúng giờ.

**Bước 1. Đo:**
- Đọc sàn đêm hiện tại trong `constants.py`, gồm `SETBACK_*` và các hằng tương đương. Ghi giá trị K thực tế.
- Trên log `fast_6` của `v6_preflush`, đo năng lượng ngoài giờ dùng để giữ sàn, tách đêm thường và cuối tuần.
- **Trần** = phần năng lượng đó. **Nếu dưới 0,5% thì dừng.**

**Bước 2. Viết `hvac/policies/v13_setback/`:**
- Tham số hóa sàn đêm. Tách sàn đêm thường và sàn cuối tuần nếu có thể nhận biết cuối tuần từ lịch tiện nghi trong metadata hoặc quan sát.
- Quét 3 mức: hiện tại − 3 K, hiện tại − 6 K, và 275 K. **Không xuống dưới 274 K.**
- Khi tham số bằng giá trị hiện tại, lệnh phải khớp từng byte.

**Bước 3. Chấm `fast_6` và tách riêng:**
- năng lượng ban đêm tiết kiệm được;
- năng lượng khởi động tăng thêm;
- phạt tiện nghi buổi sáng, **nhất là sáng thứ Hai**.

Chọn mức tốt nhất, khóa, rồi chấm `dev_14`.

**Lưu ý luật:** không đụng câu hỏi về sàn 265–268 K của thread 765646.

---

## T4 · Sửa nhận biết phòng trống (số bản: `v14`)

**Giả thuyết.** Trong `occupancy.py`, nếu có người đến sau khi có người đi thì `day_off = True` và bộ nhận biết tắt cả ngày. Như vậy mất phần tiết kiệm buổi chiều ở những ngày bình thường có người ra vào lúc trưa.

**Bước 1. Đo (log `fast_6`, và log `dev_14` nếu có):**
- Mỗi ngày: lỗi có kích hoạt không, vào giờ nào, và sau đó còn bao nhiêu phòng-giờ trống bị bỏ lỡ.
- **Trần** = năng lượng của các phòng-giờ đó nếu được nới như v3 vẫn làm khi nhận biết hoạt động. **Nếu dưới 0,3% thì dừng.**

**Bước 2. Viết `hvac/policies/v14_occ_fix/`:**
- Thay việc khóa cả ngày bằng cách đặt lại trạng thái đi/đến theo từng đoạn. Một lần có người đến chỉ hủy nhận biết đến lần giảm người kế tiếp, không hủy cả ngày.
- **Giữ nguyên** `OCC_RELEASE_*` và `EMPTY_CONFIRM_HOURS` của CMA.
- **Chốt chuẩn hóa số người:** nếu `num_occupants` không nguyên và ≤ 1 thì nhân 125. Bình thường chốt này không kích hoạt; ghi số lần kích hoạt.
- Ngoài các ngày có lỗi, lệnh phải khớp từng byte với `v6_preflush`.

**Bước 3.** Chấm `fast_6`, rồi `dev_14`. Báo phạt tiện nghi ở các bước có ít người, vì đây là rủi ro chính.

**Ngoài phạm vi:** HMM theo từng phòng; nới `OCC_RELEASE_COLD` vượt giá trị CMA (bản nới 3 K đã thất bại với tỷ lệ phạt 42,6%).

---

## T5 · Nhánh `feat/ml-hbd-phase0-7` (số bản: `v15a`, `v15b`…)

**Mục tiêu.** Đo xem nhánh nghiên cứu có thật sự tốt hơn `main` trên cùng thang đo không, rồi ghép riêng từng thành phần tốt lên `main`.

**Bước 1. So sánh trên cùng thang đo:**
- `git worktree add ..\wt-t5-feat b2598ab`.
- Xác định bản tốt nhất của nhánh, ví dụ `hbd_value_v3`, và ghi rõ đã chọn theo tiêu chí nào.
- Chấm bản đó trên **14 cặp dev**, cùng seed và cùng số bước, so ghép cặp với `v6_preflush`.
- Ghi rõ: điểm 0.00664 trên `official_30` **không so được** với Kaggle.

**Bước 2. Liệt kê và ghép riêng từng thành phần.** Liệt kê các thành phần độc lập của nhánh (AlignedCostModel 4A, AHU liên tục 4B, nước nóng theo nhu cầu 4C, RLS biến thể D, Value-guided preflush). Với mỗi thành phần:
- ghép **một mình** lên `v6_preflush` trong worktree của track: `hvac/policies/v15a_<tên>/`…;
- giữ tham số CMA của v3;
- khi tắt, lệnh phải khớp từng byte với nền;
- chấm `fast_6`.

**Bước 3.** Thành phần nào qua `fast_6` thì khóa và chấm `dev_14`. Tối đa 3 thành phần lên dev; chọn theo `fast_6` và ghi lý do.

**Ràng buộc riêng:**
- **không merge cả nhánh**;
- giữ checkpoint ML nhúng trong mã (không tải tệp lúc chạy);
- ghi SHA-256 của checkpoint.

**Báo thêm:** bảng so sánh nhánh `feat` với `v6_preflush` theo khí hậu; với mỗi thành phần ghi lý do qua hoặc loại.

---

## T6 · Tập tòa sinh thêm và CMA-ES lượt 3 (số bản: `v16`)

**Mục tiêu.** Sửa nguyên nhân overfit của CMA-ES lượt 2: train −1,0% nhưng dev chỉ −0,195%, phạt tiện nghi bằng 78,7% phần tiết kiệm.

**Giai đoạn A (bắt đầu ngay, ít CPU):**
1. Sinh 24–32 tòa bằng `floor_generator` và phân phối vật liệu công khai trong `starter-kit`.
   - Seed 1000–1031.
   - Kiểm tra không trùng tòa hay seed với dev (600–799), D5 và OOD (500–599).
   - Ghép với các dải thời tiết train công khai. **Không dùng dải thuộc eval_suite.**
2. Báo phân bố diện tích, số phòng, số AHU, hệ số U và khí hệ, so với 6 tòa train gốc.
3. Lưu kịch bản ra `experiments/synthetic/` (không commit), kèm manifest nhỏ được commit.
4. Viết `research/energy/tune_v16.py`, dựa trên `tune_hbd.py`, với các thay đổi:
   - bản nền nhận tên phiên bản bất kỳ qua `hvac:`;
   - cửa sổ 7–10 ngày;
   - 8–10 kịch bản chọn từ tập sinh, phủ đủ khí hậu, **tỷ trọng mùa đông khoảng 40%** theo tỷ trọng điểm;
   - ứng viên làm phạt tiện nghi tăng quá 25% phần tiết kiệm so với nền trên cùng kịch bản thì bị cộng phạt lớn ngay lúc train;
   - mỗi ứng viên chấm trung bình 2 seed người (73001 và 73002);
   - thư mục kết quả mới, **không ghi đè** lượt 1 và lượt 2.

**Giai đoạn B (chỉ chạy khi chủ dự án báo bản nền, thường là bản gộp `v20`):**
1. Chọn 6–10 tham số nhạy nhất từ phân tích độ nhạy nhanh: ±1 bước trên 2 kịch bản cho mỗi tham số, gồm cả tham số mới của các track đã qua. Ghi lý do chọn.
2. Ước tính thời gian trước khi chạy. Nếu quá 24 giờ thì giảm quy mô.
3. Chạy nền, có khôi phục khi bị ngắt. Chọn đúng 1 ứng viên theo train, khóa SHA-256, rồi chấm `dev_14` một lần.
4. Báo các tham số chạm biên, và so khoảng cách giữa train và dev với lượt 2.

---

## T7 · Giảm gas của nồi hơi và bình nước nóng (số bản: `v17`)

**Bối cảnh.** Phạt tiện nghi chưa tới 1% điểm. Điểm gần như toàn bộ là năng lượng và carbon. Ở Fairbanks, carbon chiếm khoảng 70% điểm của khí hậu, tức khoảng 29% tổng điểm, và phần lớn carbon đến từ gas (số liệu nhánh `feat` trên `official_30`, xem `reports/tracks/t5.md`). v8 (điểm đặt nước theo tải coil) hòa trên Kaggle với 0.00944, nên **đừng lặp lại v8**. Phải đo gas đi đâu trước.

**Bước 1. Đọc simulator, chỉ đọc mã, trích dòng vào báo cáo.**
- Mô hình bình nước nóng: thể tích, nhiệt dung, hệ số tổn thất ra môi trường. Tổn thất phụ thuộc nhiệt độ bình hay nhiệt độ môi trường nào?
- Hiệu suất nồi hơi có phụ thuộc nhiệt độ nước hay tải không? Có giới hạn công suất không?
- Hệ số carbon của gas so với điện. Có giá điện hoặc carbon theo giờ không?
- Khi AHU tắt, bơm và van nước còn tiêu thụ hay gây tổn thất gì không?

**Bước 2. Phân rã gas trên log `fast_6` của `v6_preflush`.** Thêm logger nếu cần. Thêm 2 ca dev mùa đông dài 30 ngày nếu đã có log.
- Tách gas thành **(a)** nhiệt cấp cho coil AHU, chia tiếp phần sưởi gió ngoài và phần sưởi tải phòng; **(b)** tổn thất giữ nhiệt bình; **(c)** nạp hoặc tăng nhiệt bình (BOOST). Tách theo khung giờ (đêm, khởi động sáng, giờ làm, cuối ca) và theo khí hậu.
- Quy từng phần ra điểm, gồm năng lượng và carbon.
- **Trần** của mỗi phần là phần có thể tránh được về mặt vật lý. Ví dụ:
  - phần (b) khi giữ bình ở nhiệt độ tối thiểu mà coil cần;
  - phần (c) khi không nạp bình vô ích, tức nạp mà sau đó không dùng hết trước khi nguội.

  Nêu rõ giả định của từng trần.
- **Nếu tổng trần của (b) và (c) dưới 0,5% tổng điểm `fast_6`:** dừng phần nồi hơi và ghi rằng gas chủ yếu đi vào coil. Phần đó thuộc T1 và T2, nên chỉ báo số liệu cho hai track này.

**Bước 3. Viết `hvac/policies/v17_boiler/` nếu trần đủ lớn, chọn theo phần có trần lớn nhất.**
- **(b) lớn:** đặt nhiệt độ bình theo nhu cầu coil dự báo cho vài bước tới, ví dụ nhiệt độ cấp tối thiểu cần để coil đạt công suất HBD yêu cầu, cộng một biên. Giữ bình ở mức IDLE thấp hơn khi AHU tắt dài.
  - Phải khác v8 ở chỗ dùng **dự báo** chứ không dùng tải hiện tại. Ghi rõ khác biệt với v8 trong báo cáo.
- **(c) lớn:** chỉ BOOST khi AHU sắp bật trong N bước, và không BOOST ở cuối ca hay ngày không có người.
- Thêm hai chốt: không để bình dưới mức coil cần khi có người, và phạt tiện nghi không tăng quá 25% phần tiết kiệm.
- Khi tắt tính năng, lệnh phải khớp từng byte với `v6_preflush`.

**Bước 4.** Chọn 3–4 tổ hợp tham số trên `fast_6` và báo riêng nhóm mùa đông. Khóa tổ hợp tốt nhất, rồi chấm `dev_14`.

**Báo thêm:**
- bảng phân rã gas (a), (b), (c) theo khí hậu và khung giờ;
- so sánh với v8;
- số liệu gas của coil AHU để chuyển cho T1 và T2.
