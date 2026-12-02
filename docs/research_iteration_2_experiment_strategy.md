# Research Iteration 2 — Protocol thí nghiệm

**Trạng thái:** đề xuất trước khi chạy; mọi scenario, cấu hình và acceptance gate mới phải được đóng băng trước benchmark đầu tiên.
**Mục tiêu:** tìm hiểu vì sao policy phản ứng kém ở một số điều kiện, sửa từng cơ chế độc lập, rồi chỉ chọn controller có lợi ích lặp lại trên validation chưa dùng.

## 1. Quy ước provenance và loại bằng chứng

Mỗi báo cáo/manifest phải phân biệt bốn trạng thái:

1. **Đã đo:** giá trị xuất hiện trong log, CSV, notebook result hoặc scorer output đã kiểm chứng.
2. **Đã xác minh trong source:** hành vi suy ra trực tiếp từ source/config đã ghim, nhưng chưa khẳng định lợi ích trên điểm số.
3. **Giả thuyết:** cơ chế có thể gây lỗi; cần thiết kế phép so sánh để xác nhận hoặc bác bỏ.
4. **Chưa biết:** artifact/contract không có hoặc không thể đọc; ghi thành blocker, không điền bằng phỏng đoán.

Mọi run mới cần lưu: run ID; task ID; source commit và SHA-256; config/hash canonical; scenario manifest/hash; simulator revision; Python/dependency lock; seed; policy ID; worker count; episode status; đủ bước; scorer version/output; wall time; RAM/disk nếu đo được; lỗi và lần resume. Raw artifact được ghi ngoài source checkout, giữ một bản đã validate; không đưa partial attempt vào score chính thức.

Iteration 1 không bị viết lại: kết quả âm P6 và quyết định STOP MPC được lưu nguyên. Nếu R6 muốn dùng gate mới, gate phải được công bố trước khi nhìn thấy metrics mới và không được yếu hơn âm thầm so với gate P6.

## 2. Registry dữ liệu

| ID | Dữ liệu | Số lượng/đơn vị chia | Vai trò được phép | Trạng thái |
|---|---|---:|---|---|
| D0 — `PUB30-HIST` | 30 public building/weather pairs, 8.640 bước mỗi pair | 259.200 bước mỗi policy | Reference, regression và đối chiếu lịch sử | Đã dùng hết 30 pair khi chọn P5; không phải test độc lập |
| D1 — `M4-18-HIST` | 6 generated-building pairs + 12 Minneapolis pairs | 18 pair | Chẩn đoán tails và xác minh báo cáo cũ | Đã xem kết quả; không được dùng làm holdout mới |
| D2 — `R2-DEV` | Building seed mới + strips public chưa dùng; manifest theo episode | Đề xuất 8–12 pair | Sàng lọc logic/kiểm tra nhanh giữa các thay đổi | Chỉ dùng sau khi inventory tất cả seed/strip đã dùng |
| D3 — `R2-TUNE` | Building seed khác D2 + weather strip/group khác D2 | 30 cặp, khóa trước tập con 12 cặp cho R2 | Chọn tham số/ứng viên trong phase hiện tại | Không đưa vào báo cáo final; không chia timestep |
| D4 — `R2-GENERALIZATION` | Building seed riêng, climate/strip được đóng băng; có thể gồm dữ liệu weather mới công khai | 18 cặp, khóa trước các tập con cho pilot | GO/STOP ứng viên giữa các phase | Sau khi dùng, chuyển thành development evidence |
| D5 — `R2-FINAL` | Mục tiêu là 6 building × 5 weather groups chưa dùng ở bất kỳ bước chọn model nào | 30 pair | Một lần đánh giá cuối, paired với base policy | Manifest/hash khóa trước; không xem điểm để tune tiếp |

### Quy tắc chia nhóm và giới hạn dữ liệu

- Chia theo **building seed, weather station, weather strip, scenario/episode**; không chia ngẫu nhiên các timestep liên quan của cùng episode qua train/validation.
- P5 đã xem cả 30 public pairs; M4 đã xem building seeds 0500, 0501, 0502, 0504 và Minneapolis strips 1–3. Seed 503 đã sinh zone dưới ngưỡng geometry và không dùng làm run score. Không đưa các nhóm này vào D4/D5.
- Tất cả sáu weather stations có trong source hiện tại đã xuất hiện trong public/M4/transfer. Weather strips chưa dùng có thể tạo **held-out strip**, nhưng không thể gọi là held-out station. Để tuyên bố kiểm tra unseen-weather-station, R0 phải tìm nguồn weather công khai khác, kiểm tra license/format/coverage, và giữ nguyên điều kiện offline của submission. Nếu không có nguồn phù hợp, báo cáo phải nêu rõ validation chỉ là building/strip-disjoint.
- Seed ranges D2–D5 chưa được gán ở tài liệu này vì cần kiểm tra toàn bộ local run history và generator trước. R0.2 tạo danh sách seed/station/strip cụ thể, cấm giao nhau và hash manifest trước khi chạy.
- External data cần công khai, miễn phí, đủ công bằng và tương thích luật hiện hành. R0.3 lưu bản luật và ngày kiểm tra. [Kaggle competition overview](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/overview)
- Không dùng hidden scenario, test labels, leaderboard feedback, weather ID/building ID của evaluation hoặc simulator accounting exploit.

## 3. Metrics và comparison protocol

### Primary metric

Official score là equal-weight mean trên scenario pairs của `abs(total_reward / 8640)`, thấp hơn tốt hơn. Mọi so sánh mang nhãn official-score phải chạy đủ **8.640 bước** cho từng episode. Episode 288/720-step chỉ phục vụ smoke/diagnostics, không được đưa vào final score.

### Secondary diagnostics

Lưu per-episode và theo cohort:

- comfort/productivity regret; degree-hours ngoài heating/cooling setpoint khi occupied; số phút/zone ngoài comfort band; worst-zone và P90 deviation;
- energy cost và carbon riêng biệt; score tổng để tránh đánh đổi bị che khuất;
- heating/cooling simultaneous demand, mode occupancy/chuyển mode, thời điểm startup và recovery sau khi comfort mode đổi;
- VAV damper/reheat saturation; AHU SAT/static pressure/recirculation saturation; HWS temperature/pressure, discrete on-time và các lần bật/tắt;
- thời gian chạy, peak RSS nếu có, action invalid/NaN/bounds, exception và episode thiếu bước.

Metrics phụ giải thích hành vi và không thay official score. Các cột cụ thể phải map vào field thật của `timeseries.csv`, `reward_components.csv` và `ahu_log.csv`; không tạo field bằng suy đoán.

### Paired comparisons và quyết định

- Chạy candidate và baseline trên đúng cùng pair, cùng simulator/config schedule, đủ 8.640 bước.
- Báo cáo mean, median, P90, worst score và chênh lệch paired từng scenario. Khi có đủ independent groups, dùng paired bootstrap theo **building/weather group**, không bootstrap timestep; ghi khoảng bất định nhưng không gọi mẫu nhỏ là bằng chứng significance.
- Mức cải thiện hữu ích đề xuất trước: candidate phải giảm primary mean ít nhất **5%** so với base trên D3 và phải giữ hướng cải thiện trên D4. Ngưỡng 5% là ngưỡng quyết định thực dụng được đề xuất cho Iteration 2, không phải con số suy ra từ P5.
- Tail gate đề xuất: P90 không xấu hơn base quá **5%** và worst scenario không xấu hơn quá **10%**; không có case comfort violation nguy hiểm/không hợp lý mới; action luôn hữu hạn, đúng shape và trong bounds.
- Nếu D3 cải thiện nhưng D4 không cải thiện, chọn base cũ. Nếu sample cuối quá nhỏ để hỗ trợ gate, tăng số group trong ngân sách đã khóa hoặc dừng và ghi “inconclusive”; không nới gate sau khi xem kết quả.
- Mỗi candidate so sánh riêng với P5/strongest validated base. Không gộp nhiều thay đổi trước khi từng ablation được chấm.

## 4. Gating theo nhánh nghiên cứu

### Rule-based (R2–R5)

R2 khóa controller nền bằng 12 cặp D3 đã chọn trước, sau hai lượt đối chiếu public của nhóm PI. D4 dùng cho quyết định giữ các cải tiến R3–R5 theo quy trình dưới đây.

1. Unit tests xác minh sensor normalization, action range, zone↔AHU mapping, deadband, timestep/state reset và cases topology nhỏ/lớn.
2. Short smoke kiểm tra contract và finite/bounds; không chấm điểm.
3. Screening trên D2, đủ horizon nếu dùng để xếp hạng policy. Một vài phút đầu không thể đại diện episode 30 ngày.
4. Với R3–R5, mỗi phase đưa tối đa hai ứng viên sang D3 rồi D4, dùng một đối chứng cố định xuyên suốt phase.
5. Candidate được chọn phải pass D4, primary/tail gates và full episode. Nếu không, giữ incumbent.

### Dynamics / MPC (R6)

P6 lịch sử yêu cầu HGB thắng persistence và Ridge ở one-step lẫn six-step trên cả leave-building và leave-weather folds; HGB thua persistence ở six-step trên cả hai. Kết quả đó không đổi.

R6 trước hết tái lập baseline persistence/Ridge/HGB từ dữ liệu đã có để bảo đảm pipeline, sau đó thử bounded RC/RLS hoặc multi-step objective trên fold mới. Chỉ cho phép làm MPC khi một gate được đăng ký trước và model:

- thắng persistence **và** best linear baseline trên six-step closed/open-loop prediction ở từng group fold (đề xuất yêu cầu ≥5% lợi thế MAE để tránh “thắng” chỉ do nhiễu số học);
- không vi phạm bounded/physically plausible temperature và action assumptions;
- có lợi ích closed-loop full-horizon so với rule baseline trên D4, không chỉ prediction MAE;
- đạt tail gate tương tự rule-based.

Nếu không đạt bất kỳ điều kiện nào: **STOP MPC**, lưu metrics và không sửa retrospectively acceptance criteria.

### Residual PPO (R7)

- Trước training, policy `residual=0` phải tái tạo base action theo từng bước (within declared float tolerance), action shape/bounds hợp lệ và reward episode khớp trong tolerance.
- Pilot chỉ continuous residual; base discrete action giữ nguyên. Residual bị chặn biên theo action spec, output khởi tạo zero, mạng chia sẻ theo zone/AHU và hỗ trợ building variable-size. Không để critic/policy gắn với thứ tự zone cố định.
- Giới hạn pilot tối đa **100.000 simulator transitions** trước khi đánh giá. Chỉ mở thêm nếu D3 full-horizon mean cải thiện ≥5%, P90/worst pass, ba seed training không cho kết quả trái chiều nghiêm trọng và thời gian/RAM khả thi.
- Không tăng lên hàng triệu transitions trước khi pilot pass. Nếu zero-residual equivalence, bounded action hoặc validation bất kỳ fail thì dừng.

### Submission (R8)

Notebook chạy offline, không cài package hoặc tải file; kiểm tra local full inference entrypoint và action bounds; Kaggle notebook CPU/GPU runtime trong giới hạn 9 giờ theo overview. So sánh Kaggle chỉ có ý nghĩa khi hai notebook dùng cùng evaluation protocol; một `pid_water` run matched phải được người dùng nộp thủ công nếu cần đối chứng. Không dùng API để submit tự động.

## 5. Compute và storage model

### Số đo có sẵn

- P2 reference: 150 episode × 8.640 = 1.296.000 bước; tổng wall khoảng 12 giờ 41 phút trên 3 worker; pilot 2 episode mất khoảng 840 giây/episode. Log cũ ghi máy 6 core/12 logical, RAM khoảng 16 GB.
- P5 finalist: tổng `seconds_per_scenario` báo cáo khoảng 21.920 giây cho 30 episode, tức xấp xỉ 12 phút/episode.
- M4: 54 episode, 9 giờ 36 phút elapsed trên 2 worker; tổng wall time từng worker khoảng 19.2 giờ. Generated scenarios chậm hơn một số public pair.
- Từ các run này dùng ước lượng lập kế hoạch **0.20–0.40 CPU-hour / episode 8.640 bước**; không phải cam kết runtime. Generated geometry có thể lâu hơn.
- Raw output hiện còn khoảng 0.8 GB cho 54 M4 episodes và 2.8 GB cho 139 P5 tuning episodes, tức khoảng 15–20 MB/episode; dự trù 15–25 MB/episode, giữ thêm không gian cho charts/logs.
- Máy được kiểm tra ngày 2026-12-02: i7-12700F, 12 core/20 logical, RAM 15.8 GB, D còn 278.5 GB. Không có phép đo benchmark mới; GPU availability/VRAM chưa xác minh.

### Ngân sách theo phase

| Phase | Episodes/steps dự trù tối đa | CPU-hour dự trù | RAM / disk | Worker, resume |
|---|---|---:|---|---|
| R0 | 0 simulation | 0 | <1 GB / <0.5 GB | Không áp dụng |
| R1 | Reuse artifacts; tối đa 12 matched diagnostic reruns nếu raw PID thiếu: 103.680 steps | 0–4.8 | 1–3 GB / 1 GB | 1–2 worker; resume từng scenario |
| R2 | 60 public-reference episodes (Per-Zone PI và PI+off-hours) + 48 independent base-selection episodes (4 policies ×12 D3 pairs), tối đa thêm 30 PID raw recovery: 933.120–1.192.320 steps | 22–55 | 2–4 GB / 3–5 GB | 2 worker mặc định; ledger resumable |
| R3 | Tối đa 168 screen/finalist/group-validation episodes: 1.451.520 steps | 34–67 | 2–5 GB / 3–5 GB | 2 worker; chỉ chạy finalist sau screening gate |
| R4 | Tối đa 120 episodes: 1.036.800 steps | 24–48 | 2–5 GB / 2–4 GB | 2 worker; restart theo scenario ID |
| R5 | Tối đa 128 episodes: 1.105.920 steps | 26–52 | 2–5 GB / 2–4 GB | 2 worker; log action/plant diagnostics |
| R6 | Tái dùng dữ liệu P6. Tối đa 48 lượt mới: 414.720 bước | 0–19,2 mô phỏng + tối đa 1 fit | 4–8 GB dự trù model table / 2–5 GB | 1–2 worker; fit/metrics tách khỏi collection |
| R7 | Tối đa 100.000 training transitions + 22 full equivalence/validation episodes: 290.080 bước | 7–14 simulator + 1–4 train | 2–6 GB / 1–3 GB | 1 worker khi collect; checkpoint PPO, stop pilot sớm |
| R8 | 30 final pairs × 2 policies = 60 episode: 518.400 bước | 12–24 | 2–4 GB / 2–3 GB | 2 worker; final manifest one-shot |

Nhánh chính dự trù **584–614 lượt**, khoảng **5,05–5,30 triệu bước** và **117–246 giờ CPU** theo các mốc trên. Mức 584–614 giả định hoàn tất mọi lượt ứng viên, đã có lượt đối chứng phù hợp cho R3–R5 và chỉ thay đổi theo nhu cầu khôi phục PID ở R2. Để dự toán đủ cho so sánh theo cặp, dành thêm tối đa **168 lượt** cho một controller đối chứng cố định mỗi phase R3–R5 (3 × 56 cặp D2/D3/D4). Dùng lại kết quả khi hash source, config, episode và scorer khớp. Tính cả dự phòng, trần nhánh chính là **782 lượt**, khoảng **6,76 triệu bước** và **313 giờ CPU**, tương đương khoảng **157 giờ mô phỏng với hai worker** ở trần ước lượng. Khi cần đối chứng ablation phụ, lấy từ các lượt đã có hoặc dùng suất ứng viên trong ngân sách đã khóa.

R6/R7 có thể cộng tối đa khoảng **38 giờ CPU** gồm fit và huấn luyện nếu chạy tới cuối. R1 có thể cộng tối đa 4,8 giờ CPU cho các lượt chẩn đoán nếu chưa tính vào R2. Ước lượng trên chưa gồm thời gian viết code, làm báo cáo, chuẩn bị dữ liệu thời tiết và các kiểm tra ngắn.

Giữ tối đa 2 worker mặc định cho đến pilot đo lại; chỉ lên 3 nếu RAM khả dụng ổn định >4 GB sau khi chạy và không có swapping. Không khởi đầu ở 4 worker dù runner hỗ trợ. Cần ít nhất 50 GB free disk cho toàn Iteration 2 và raw CSV. Dùng `events.jsonl`, status/attempt directories, validate/promote từng episode; khi máy tắt, bỏ partial khỏi score nhưng giữ log rồi resume attempt mới. Khi sắp đầy ổ, nén/backup artifact đã hoàn tất trước, không xóa history đang được manifest tham chiếu.

## 6. Execution order

1. R0 hoàn thiện source/environment/data/split registry và gates.
2. R1 dùng artifact sẵn có phân tích failure trước; chỉ lên lịch rerun khi xác định metric/episode nào thiếu.
3. R2 xây đối chứng mạnh hơn và chọn base rule policy.
4. R3 → R4 → R5 là nhánh chính: decouple per-zone → schedule-aware → phối hợp action HVAC.
5. R6 chạy độc lập sau R1/R2; P6 FAIL cũ không chặn R3–R5.
6. R7 chạy độc lập sau R2 (base đã khóa); không phụ thuộc R6.
7. R8 chỉ chạy khi candidate freeze; nếu không có candidate vượt base, đóng phase với incumbent và báo rõ.

## 7. STOP criteria chung

- Missing simulator/version/data/permission/license: dừng task phụ thuộc, chỉ tiếp tục audit độc lập.
- Mismatch config/source/scenario hash hoặc episode thiếu bước: không tính score; sửa provenance trước.
- Candidate chỉ tốt ở public selection set, không cải thiện group validation: giữ incumbent.
- Candidate giảm mean nhưng vi phạm tail, actuator/action constraints, comfort, runtime Kaggle hoặc physics checks: STOP/REVISE.
- R6 không pass prediction + closed-loop gates: không MPC.
- R7 không pass zero residual equivalence hoặc pilot gate: không scale PPO.
- Khi hết ngân sách: giữ policy được hỗ trợ mạnh nhất, không thay tiêu chí hoặc chọn dựa theo leaderboard.
