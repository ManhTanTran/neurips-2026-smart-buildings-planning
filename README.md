# NeurIPS 2026 Smart Buildings — Capstone ML Project

**Đề tài:** *Geometry-Prior Adaptive Thermal Identification and Value-Guided Dispatch for Zero-Shot HVAC Control*  
**Mục tiêu cuộc thi:** Tối thiểu hóa **MAE-to-0** của reward trung bình mỗi bước (`0.6·comfort - 0.2·energy - 0.2·carbon`) trong episode 30 ngày (`8,640` bước) cho tòa nhà và khí hậu chưa từng thấy.

---

## Tổng hợp Kết quả Chính (8,640 bước/kịch bản)

| Tập đánh giá | `pid_water` *(starter-kit)* | `hbd` *(Phase 1)* | `hbd_rls_risk` *(Phase 3)* | `hbd_aligned_v2` *(Phase 4)* | **`hbd_value_v3` *(Phase 5–7)*** | Ghi chú |
|---|---:|---:|---:|---:|---:|---|
| **`dev_full_5`** (`b8` holdout, `seed=72001`) | `0.06839` *(b8)* | `0.008419` | `0.008384` | `0.008376` | **`0.008342`** *(fold b8 R0)* | `denver_6` giảm `-5.86%` |
| **OOD Holdout (8 kịch bản)** (`seed=73001`, 0 tuning) | — | `0.007767` | — | `0.007760` (`-0.09%`) | **`0.007741`** (`-0.34%`) | `phoenix_2` `-8.09%`, `0` guarded |
| **`official_30` (30 kịch bản)** (`seed=72001`) | **`0.054141`** | — | — | — | **`0.006640`** (**`-87.74%`**) | `259,200` bước, `6.30 ms/step`, `0` lỗi |

---

## Cấu trúc Thư mục Dự án

- `configs/validation_folds.yaml`: Đóng băng split `dev_fast_5`, `dev_full_5`, `official_30` và `ood_final` (`seed=73001`, loại `17321`).
- `research/`:
  - `features/geometry.py`: Trích xuất 23 đặc trưng hình học & tiếp xúc tường liên phòng từ `zone_map`.
  - `baselines/hbd_policy.py`: Bản trích xuất nguyên văn `HeatBalanceDispatchPolicy` (Apache-2.0, `nmindui`).
  - `policies/hbd_rls_policy.py`: Geometry Prior (`Ridge`) + 2D Flux-Conserving Bayesian RLS + Risk Margin.
  - `policies/hbd_aligned_policy.py`: Chuẩn hóa trọng số ToU/carbon/comfort + HWS theo nhu cầu.
  - `policies/hbd_value_policy.py`: Value-Guided Bellman Economizer & Pre-Flush (`EntityMLP Direct` thuần NumPy).
  - `submission/build_v{1,2,3}_notebook.py`: Đóng gói notebook tự khép kín ngoại tuyến cho Kaggle.
- `kaggle_submission/`:
  - **`hbd-value-v3.ipynb`** (`338,221` bytes — bản nộp chính).
  - **`hbd-aligned-v2.ipynb`** (`138,546` bytes — bản dự phòng Phase 4).
  - `hbd-rls-v1.ipynb` (`112,391` bytes — bản Phase 3).
- `tests/`: Bộ kiểm thử toàn diện (`46` tests: hình học, observer/RLS, cost parity, Bellman optimality, stress test, audit & parity 6/6 tòa nhà).
- `reports/`: Toàn bộ báo cáo Phase 0–7, báo cáo tổng kết `final_capstone_report.md` và bộ 12 slide `final_presentation_slides.md`.
- `starter-kit/`: Repository chuẩn của cuộc thi (giữ nguyên vẹn hoàn toàn, không chỉnh sửa).

---

## Lệnh Tái tạo & Kiểm thử

```powershell
# Chạy toàn bộ test suite (46 tests: unit + stress + submission parity 6/6 tòa nhà)
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/ -v

# Dựng lại notebook nộp Kaggle chính thức hbd-value-v3.ipynb
.\.venv\Scripts\python.exe -u -X utf8 research/submission/build_v3_notebook.py

# Chạy chấm điểm 30 kịch bản chính thức (official_30)
.\.venv\Scripts\python.exe -u -X utf8 research/eval_runner.py --suite official_30 --policy research.policies.hbd_value_policy:HBDValueDeployPolicy --policy-name hbd_value_v3 --steps 8640 --seed 72001 --workers 3 --out-dir experiments/phase7/official_30
.\.venv\Scripts\python.exe -X utf8 starter-kit\score_leaderboard.py experiments/phase7/official_30 --policy hbd_value_v3 --expect 30
```

---

## Chỉ mục Báo cáo
1. [Báo cáo Phase 0 — Kiểm toán Simulator](file:///c:/neurips-2026-smart-buildings-planning/reports/phase0_simulator_audit.md)
2. [Báo cáo Phase 1 — EDA & Baseline Splits](file:///c:/neurips-2026-smart-buildings-planning/reports/eda/report.md)
3. [Báo cáo Phase 2 — Đặc trưng Hình học & ZoneObserver](file:///c:/neurips-2026-smart-buildings-planning/reports/phase2_observer_and_geometry.md)
4. [Báo cáo Phase 3 — Geometry Prior + 2D RLS](file:///c:/neurips-2026-smart-buildings-planning/reports/phase3_rls_ml_prior.md)
5. [Báo cáo Phase 4 — Aligned Cost Dispatch](file:///c:/neurips-2026-smart-buildings-planning/reports/phase4_aligned_dispatch.md)
6. [Báo cáo Phase 5 — Value-Guided ADP](file:///c:/neurips-2026-smart-buildings-planning/reports/phase5_value_guided_adp.md)
7. [Báo cáo Phase 6 — OOD Generalization, Explainability & Stress Test](file:///c:/neurips-2026-smart-buildings-planning/reports/phase6_ood_explainability_stress.md)
8. [Báo cáo Phase 7 — Kiểm toán Submission & Official 30](file:///c:/neurips-2026-smart-buildings-planning/reports/phase7_submission_audit.md)
9. [Báo cáo Tổng kết Đồ án (Capstone Report)](file:///c:/neurips-2026-smart-buildings-planning/reports/final_capstone_report.md)
10. [Bộ 12 Slide Thuyết trình (Presentation Deck)](file:///c:/neurips-2026-smart-buildings-planning/reports/final_presentation_slides.md)
