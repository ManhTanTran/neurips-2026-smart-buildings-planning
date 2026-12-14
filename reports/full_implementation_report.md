# Báo cáo tổng kết triển khai — NeurIPS 2026 Smart Buildings HVAC

**Ngày cập nhật:** 2026-12-02 (Asia/Saigon)  
**Trạng thái:** Phases 1–8 trong implementation plan đã được đóng. Phase 7 kết thúc bằng quyết định STOP theo gate P6; Phase 8 có kết quả submission Kaggle do người dùng cung cấp.  
**Controller được chọn:** Hybrid P5, `reheat_mode=binary`.

## Tóm tắt điều hành

Đã kiểm kê dữ liệu và protocol cuộc thi, chạy baseline chính thức, xây feature/policy xử lý topology biến đổi, benchmark và tune hybrid controller, hoàn tất grouped holdout M4, thu thập/đánh giá dynamics theo held-out building/weather, rồi đóng gói policy P5 thành Kaggle notebook tự chứa.

Kết quả local chính của controller cải thiện qua các vòng: `pid_water` **0.05787**, P4 hybrid **0.04653**, P5 selected **0.04311** trên 30 public training scenario pairs; metric là trung bình đều `abs(total_reward / 8640)`, thấp hơn tốt hơn. M4 grouped-holdout gate PASS. P6 model gate FAIL vì six-step rollout của HGB không vượt persistence, nên P7 dừng trước khi triển khai MPC.

Người dùng đã nộp notebook có source khớp P5 trên Kaggle; ảnh submission được cung cấp hiển thị **Succeeded**, score **0.05893**. Điểm Kaggle đến từ evaluation scenarios khác với 30 public training pairs dùng để tính score local; không thể xem chênh lệch số học là so sánh trên cùng tập.

## Kết quả theo phase

| Phase | Việc đã triển khai | Kết quả/kết luận |
|---|---|---|
| **1 — Data inventory & EDA** | Đọc scenario manifest, building/weather assets, runtime interface, topology, schedules và weather windows. | 30 cặp public từ 6 building definitions và 5 weather stations; 30-day windows, 8.640 bước/episode; topology 30–85 zone và 3–9 AHU. EDA và giới hạn được lưu trong `reports/eda/`. |
| **2 — Baselines** | Chạy 5 policy baseline trên đúng 30 cặp đủ horizon: 150 episode, tổng 1.296.000 control steps. | `pid_water` là baseline tốt nhất trong các policy chuẩn với **0.05787**; `fixed_setpoint` 0.06708, `pid` 0.07068, `bang_bang` 0.24150. Đây là local public-training result. |
| **3 — Feature engineering** | Tạo accessor theo tên field, feature theo zone/AHU/time, action mapping theo runtime `action_spec`, và kiểm tra topology nhỏ/lớn. | Policy code không phụ thuộc một vector shape cố định; biến đổi theo số zone/AHU. Các chi tiết và test nằm trong starter-kit overlay và implementation plan. |
| **4 — Hybrid controller** | Implement mode idle/heating/cooling, điều khiển AHU/zone/HWS; chạy ablation và full-horizon benchmark 30 cặp. | P4 đạt **0.04653**, tốt hơn `pid_water` **19.6%** trên local public set. M4 grouped-holdout gate PASS: P4 tốt hơn PID 18.93% trên leave-building và 10.64% trên leave-weather. |
| **5 — Parameter tuning** | Seeded one-factor search, full-horizon finalist scoring, khóa config, rồi chạy generated transfer proxy và M4. | Chọn `trial-01-reheat_mode-binary`, score **0.04311**, cải thiện **7.36%** so với P4 trên 30 public pairs. P5 cũng có cohort mean thấp hơn P4 ở cả hai M4 holdout. |
| **6 — HVAC dynamics** | Thu transition bằng 15 episode P5 + 15 `pid_water`; train Ridge/HGB và giữ nguyên nhóm building/weather khi validation. | 30/30 episode, 259.200 transition steps, 13.953.600 zone-transition targets; HGB thắng one-step nhưng trượt six-step gate ở cả hai fold. |
| **7 — MPC & generalization** | Dùng gate định trước để quyết định có nên tích hợp learned dynamics/MPC; tổng hợp grouped-holdout tails. | **STOP MPC.** Không thêm MPC, GNN hoặc residual RL; giữ P5. Gate fail là kết quả hoàn chỉnh theo DoD có điều kiện, không phải phase còn dang dở. |
| **8 — Kaggle package** | Tạo notebook tự chứa, kiểm tra action contract/bounds trên local simulator, đối chiếu notebook người dùng nộp. | Local validation pass 8 scenario; Kaggle screenshot cho thấy submission P5 **Succeeded**, score **0.05893**. Embedded policy source hashes khớp bản P5 đã khóa. |

## P6 gate và quyết định P7

MAE theo Kelvin, equal-scenario-weight; rollout 6 bước tương đương 30 phút.

| Holdout fold | One-step persistence | One-step Ridge | One-step HGB | 6-step persistence | 6-step Ridge | 6-step HGB | Gate |
|---|---:|---:|---:|---:|---:|---:|---|
| Leave building out (`building_train_8`) | 0.48861 | 0.42191 | **0.25504** | **0.71360** | 1.47713 | 0.79528 | **FAIL** |
| Leave weather station out (Singapore) | 0.52026 | 0.35527 | **0.17434** | **0.47802** | 1.21790 | 0.48414 | **FAIL** |

Gate yêu cầu HGB vượt cả persistence lẫn Ridge ở one-step và six-step trên cả hai folds. HGB dự đoán tức thời tốt, nhưng six-step MAE cao hơn persistence 0.08168 K ở building holdout và 0.00612 K ở weather holdout. P7 vì vậy dừng trước MPC. Free-rollout replay actions/weather/schedule/context tương lai đã quan sát; đây không phải closed-loop policy evaluation.

## Kết quả Kaggle và cách diễn giải

Notebook người dùng cung cấp là `machine-learning.ipynb`; các embedded source hash là:

- `policy_features.py`: `ab4b32213c735f4a16905376108ff1be1a9d61bff144d06644afe4354cca7060`
- `hybrid_policy.py`: `d1b1791da2d17c6aaa1aadf94df12f8d8b0b5331277e7981d77ae49f194dd54f`

Hai hash khớp với P5 package; config có `reheat_mode=binary`. Vì vậy score **0.05893** trong ảnh là kết quả submission P5, dù tên trên Kaggle là `Machine learning - Version 2`.

- So với score local P5 0.04311, 0.05893 cao hơn khoảng **36.7%** theo số học. Hai score dùng tập scenario khác nhau nên đây là dấu hiệu transfer gap, không phải phép so sánh cùng episodes.
- M4 P5 mean là 0.05327 trên generated-building cohort và 0.04844 trên Minneapolis weather cohort. P5 vẫn thua PID trên cả ba generated Phoenix pairs và có tail score 0.09896 ở `building_train_7/minneapolis_2`; các case tails có thể làm kết quả trên evaluation khác với public training average.
- `pid_water` local score 0.05787 cũng được tính trên 30 public training pairs. Chưa có PID Kaggle submission matched, nên chưa thể khẳng định P5 hơn hay kém PID trên Kaggle.
- Mốc `ki=0.02` trong config là integral-gain parameter, không phải score tổng hợp. Trong các report đã lưu, PID aggregate không phải 0.02.
- Score/status được lấy từ screenshot người dùng cung cấp; không có Kaggle API log hoặc per-scenario hidden evaluation output để xác định chính xác case nào làm score tăng.

## Giới hạn và việc còn lại

Không còn phase nào trong implementation plan hiện tại. Các điểm cần giữ đúng khi đọc kết quả:

1. Local 0.04311 là score trên public training pairs; Kaggle 0.05893 là score từ submission evaluation khác.
2. M4 chứng minh cohort average trên một số grouped holdout, không chứng minh thắng mọi building/weather hoặc hidden test.
3. P6 model gate chỉ kiểm tra dynamics model và MPC eligibility; nó không phải score test của controller P5.
4. Chưa có `pid_water` notebook chạy trên cùng Kaggle evaluation; đó là đối chứng hữu ích cho một vòng experiment tiếp theo.

## Tài liệu và artifacts

- [EDA và inventory](eda/report.md)
- [Baseline benchmark](baselines/baseline-reference-30x8640-v1.md)
- [P4 controller và full score](controllers/hybrid-p4-v1.md)
- [M4 grouped holdout](controllers/hybrid-m4-grouped-holdout-v1.md)
- [P5 tuning](tuning/hybrid-p5-v1.md)
- [P6 dynamics validation](model/dynamics_validation.md)
- [P7 generalization decision](generalization.md)
- [P8 submission report](submission/final.md)
- [Kaggle screenshot/notebook evidence record](submission/kaggle_result.json)
- [Consolidated machine-readable manifest](submission/final_results.json)
- [Phase checklist](../docs/archive/implementation_plan.md)
