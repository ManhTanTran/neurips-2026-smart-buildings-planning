# Manifest phát hành HVAC

Phạm vi v0–v5, công cụ và kiểm thử, bảng kết quả theo phase, danh mục notebook và các tài liệu nguồn được dẫn.

- Tổng cộng 118 tệp thuộc phạm vi kiểm tra, cộng manifest này. Tổng dung lượng ngoài manifest là 2,640,510 byte.
- 85 tệp thêm hoặc thay đổi so với đầu nhánh `8121c75`, cộng manifest này. Dung lượng các bản tệp ngoài manifest là 2,104,356 byte.
- Quét mẫu thông tin xác thực và Base64 dài trên 118 tệp. Mẫu khớp thông tin xác thực hoặc khối Base64 dài trong phạm vi phát hành là 0. Có 0 tệp dùng từ khóa liên quan trong tài liệu hoặc mã; các mẫu giá trị bí mật được kiểm tra riêng.
- 9 notebook HBD qua kiểm tra import và ghi nguồn Apache-2.0. SHA-256 của sáu notebook v0–v5 khớp bảng phiên bản.
- Bỏ theo dõi 79 tệp cấu hình `.agents/` đã có trên nhánh. Các commit cũ vẫn được giữ trong lịch sử.

Kích thước manifest là 11,045 byte.

## Tệp phát hành

| Tệp | Byte | So với 8121c75 |
| --- | ---: | --- |
| `.gitignore` | 3,366 | Cập nhật |
| `README.md` | 12,465 | Cập nhật |
| `docs/ARCHITECTURE.md` | 6,844 | Cập nhật |
| `docs/VERSIONS.md` | 2,405 | Cập nhật |
| `docs/implementation_plan.md` | 69,067 | Cập nhật |
| `docs/occupancy_inference_plan.md` | 25,966 | Thêm |
| `docs/research_iteration_2_experiment_strategy.md` | 17,361 | Đã có |
| `docs/research_iteration_2_learning_roadmap.md` | 18,888 | Đã có |
| `docs/research_iteration_2_plan.md` | 56,449 | Cập nhật |
| `docs/score_improvement_plan.md` | 12,084 | Thêm |
| `hvac/__init__.py` | 87 | Đã có |
| `hvac/common/__init__.py` | 1,639 | Đã có |
| `hvac/policies/v0_baseline/LICENSE` | 11,560 | Đã có |
| `hvac/policies/v0_baseline/SOURCE.md` | 454 | Đã có |
| `hvac/policies/v0_baseline/policy.py` | 31,301 | Đã có |
| `hvac/policies/v1_modular/constants.py` | 3,843 | Đã có |
| `hvac/policies/v1_modular/dispatch.py` | 4,621 | Đã có |
| `hvac/policies/v1_modular/hot_water.py` | 2,151 | Đã có |
| `hvac/policies/v1_modular/observer.py` | 5,035 | Đã có |
| `hvac/policies/v1_modular/occupancy.py` | 3,530 | Đã có |
| `hvac/policies/v1_modular/policy.py` | 10,590 | Đã có |
| `hvac/policies/v1_modular/schedule.py` | 3,592 | Đã có |
| `hvac/policies/v2_hot_guard/policy.py` | 3,429 | Đã có |
| `hvac/policies/v3_cma/constants.py` | 795 | Đã có |
| `hvac/policies/v3_cma/policy.py` | 283 | Đã có |
| `hvac/policies/v4_last_step/constants.py` | 249 | Đã có |
| `hvac/policies/v4_last_step/policy.py` | 1,873 | Đã có |
| `hvac/policies/v5_tank_drain/constants.py` | 267 | Đã có |
| `hvac/policies/v5_tank_drain/policy.py` | 925 | Đã có |
| `hvac/registry.py` | 1,735 | Đã có |
| `hvac/versions.json` | 23,334 | Cập nhật |
| `kaggle_submission/README.md` | 5,314 | Thêm |
| `kaggle_submission/energy-hbd-cma.ipynb` | 58,052 | Thêm |
| `kaggle_submission/energy-hbd-e4.ipynb` | 54,541 | Thêm |
| `kaggle_submission/energy-hbd.ipynb` | 52,699 | Thêm |
| `kaggle_submission/hot-loop-flow-weighted-return-v1.ipynb` | 152,542 | Thêm |
| `kaggle_submission/occupancy-p0.ipynb` | 149,052 | Thêm |
| `kaggle_submission/occupancy-v1.ipynb` | 954,978 | Thêm |
| `kaggle_submission/v0_baseline.ipynb` | 55,997 | Đã có |
| `kaggle_submission/v1_modular.ipynb` | 62,690 | Đã có |
| `kaggle_submission/v2_hot_guard.ipynb` | 67,209 | Đã có |
| `kaggle_submission/v3_cma.ipynb` | 68,885 | Đã có |
| `kaggle_submission/v4_last_step.ipynb` | 71,921 | Đã có |
| `kaggle_submission/v5_tank_drain.ipynb` | 73,783 | Đã có |
| `reports/baselines/baseline-reference-30x8640-v1.md` | 8,210 | Cập nhật |
| `reports/controllers/hot_loop_research_methods.md` | 16,159 | Thêm |
| `reports/controllers/hybrid-m4-grouped-holdout-v1.md` | 6,965 | Thêm |
| `reports/controllers/hybrid-p4-v1.md` | 6,940 | Cập nhật |
| `reports/eda/report.md` | 30,280 | Cập nhật |
| `reports/energy/cma_hbd.md` | 1,808 | Thêm |
| `reports/energy/e1-dev.md` | 2,741 | Thêm |
| `reports/energy/e1.md` | 4,848 | Thêm |
| `reports/energy/e2.md` | 5,125 | Thêm |
| `reports/energy/phoenix-guard-dev.md` | 3,032 | Thêm |
| `reports/full_implementation_report.md` | 8,240 | Thêm |
| `reports/generalization.md` | 5,379 | Thêm |
| `reports/model/dynamics_validation.md` | 4,389 | Thêm |
| `reports/occupancy/p0.md` | 1,594 | Thêm |
| `reports/occupancy/p1.md` | 2,346 | Thêm |
| `reports/occupancy/p2.md` | 2,246 | Thêm |
| `reports/occupancy/p3_expanded.md` | 8,675 | Thêm |
| `reports/occupancy/p4_5.md` | 1,968 | Thêm |
| `reports/occupancy/p5_2.md` | 657 | Thêm |
| `reports/occupancy/p6.md` | 2,948 | Thêm |
| `reports/occupancy/smooth_two_hour_30d/README.md` | 4,643 | Thêm |
| `reports/research_iteration_2/kaggle_cpu_benchmark/report.md` | 1,709 | Thêm |
| `reports/research_iteration_2/phase_results_at_stop.md` | 9,449 | Thêm |
| `reports/research_iteration_2/r0_2/report.md` | 2,799 | Thêm |
| `reports/research_iteration_2/r1_2/report.md` | 1,969 | Thêm |
| `reports/research_iteration_2/r2_5/benchmark.md` | 976 | Thêm |
| `reports/research_iteration_2/r3_gate/d3_gate.md` | 2,108 | Thêm |
| `reports/research_iteration_2/r3_gate/d4_progress.md` | 3,071 | Thêm |
| `reports/research_iteration_2/r4/d2_gate.md` | 1,902 | Thêm |
| `reports/research_iteration_2/r5/d2_gate.md` | 1,864 | Thêm |
| `reports/research_iteration_2/r6_2/report.md` | 1,991 | Thêm |
| `reports/research_iteration_2/r7_4/d3_gate.md` | 1,478 | Thêm |
| `reports/research_iteration_2/r8_4/preparation.md` | 1,395 | Thêm |
| `reports/submission/final.md` | 5,709 | Thêm |
| `reports/tuning/hybrid-p5-v1.md` | 9,506 | Thêm |
| `reports/versions/v0.md` | 2,683 | Đã có |
| `reports/versions/v1.md` | 2,597 | Đã có |
| `reports/versions/v2.md` | 1,865 | Đã có |
| `reports/versions/v3.md` | 2,299 | Cập nhật |
| `reports/versions/v4.md` | 2,052 | Đã có |
| `reports/versions/v5.md` | 2,264 | Đã có |
| `research/energy/breakdown.py` | 5,271 | Thêm |
| `research/energy/external/heat_balance_dispatch.py` | 31,301 | Thêm |
| `research/energy/package.py` | 7,314 | Thêm |
| `research/energy/policies.py` | 19,932 | Thêm |
| `research/energy/study.py` | 19,205 | Thêm |
| `research/energy/tune_hbd.py` | 15,864 | Thêm |
| `research/iteration2/prepare_iteration2_scenarios.py` | 5,107 | Thêm |
| `research/occupancy/base_policy.py` | 976 | Thêm |
| `research/occupancy/benchmark_p0.py` | 7,322 | Thêm |
| `research/occupancy/benchmark_p4.py` | 9,131 | Thêm |
| `research/occupancy/benchmark_recovery.py` | 14,945 | Thêm |
| `research/occupancy/compare_online.py` | 5,420 | Thêm |
| `research/occupancy/expand_p3.py` | 5,291 | Thêm |
| `research/occupancy/features.py` | 8,244 | Thêm |
| `research/occupancy/make_dataset.py` | 24,759 | Thêm |
| `research/occupancy/numpy_predictor.py` | 1,817 | Thêm |
| `research/occupancy/occupancy_policy.py` | 3,961 | Thêm |
| `research/occupancy/online.py` | 13,228 | Thêm |
| `research/occupancy/package_p0.py` | 5,497 | Thêm |
| `research/occupancy/package_recovery.py` | 9,998 | Thêm |
| `research/occupancy/recovery_policy.py` | 3,637 | Thêm |
| `research/occupancy/rollout.py` | 11,857 | Thêm |
| `research/occupancy/train_online.py` | 6,195 | Thêm |
| `research/occupancy/validate_recovery.py` | 9,048 | Thêm |
| `research/submission/validate_notebook.py` | 9,077 | Thêm |
| `tests/hvac/test_end_of_shift.py` | 2,975 | Thêm |
| `tests/hvac/test_parity.py` | 2,131 | Thêm |
| `tools/__init__.py` | 60 | Thêm |
| `tools/archived_results.py` | 1,142 | Thêm |
| `tools/build_notebook.py` | 5,073 | Thêm |
| `tools/parity.py` | 3,810 | Thêm |
| `tools/run_version.py` | 5,889 | Thêm |
| `tools/update_versions.py` | 12,303 | Thêm |

## SHA-256 notebook HBD

| Notebook | SHA-256 |
| --- | --- |
| `kaggle_submission/energy-hbd-cma.ipynb` | `46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b` |
| `kaggle_submission/energy-hbd-e4.ipynb` | `2350a319af9c1c9265aba1198a7d213663cfb1459c16bf8ec25fec5f353ae27b` |
| `kaggle_submission/energy-hbd.ipynb` | `a0e8d8941abf9238e124f0c6c8004cbfe54f37d11ddd5a74c30098cdad14c35b` |
| `kaggle_submission/v0_baseline.ipynb` | `523d6f56958056e4ee35908d6820ff74b5808c13e841a01a81130f040de0ff37` |
| `kaggle_submission/v1_modular.ipynb` | `267db9bafd13aaace7a150707426cf83b104732393813cd6dd5bb476ac8cadb6` |
| `kaggle_submission/v2_hot_guard.ipynb` | `f199d2da439f591036fefa1362a4c866d7724dfd92db6c9d9b74bb1215d9edd2` |
| `kaggle_submission/v3_cma.ipynb` | `d47804bfae9d7968d64a085108f5c2c14751985cdd74fb4918587baf084fd722` |
| `kaggle_submission/v4_last_step.ipynb` | `c08267b472e9d635892d5720ca526073a497f9f732c1bbf8948c67d639df0bca` |
| `kaggle_submission/v5_tank_drain.ipynb` | `cd57dfb134b6fbe3f84692dca5f0ce02e14f973cfd87aa432d4777c378c85a5b` |

## Tệp và thư mục giữ tại máy

| Đường dẫn | Lý do |
| --- | --- |
| `kaggle_submission/machine-learning.ipynb` | Bản P5 lưu tại máy theo xác nhận của chủ dự án. Notebook có khối Base64 dài 10.312 ký tự. |
| `kaggle_submission/neurips_2026_smart_buildings_hybrid_p5.ipynb` | Bản đóng gói P5 lưu tại máy theo xác nhận của chủ dự án. Notebook có khối Base64 dài 10.312 ký tự. |
| `kaggle_submission/energy-hbd-p6.ipynb` | Thử nghiệm đã loại. Bản cũ import SciPy, vượt danh sách thư viện cho phép của chuỗi HBD. |
| `kaggle_submission/smart_buildings_kaggle_cpu_benchmark.ipynb` | Notebook đo tốc độ, lưu workspace. Có khối mã Base64 dài. |
| `kaggle_submission/iteration2_pid_water/neurips_2026_smart_buildings_pid_water.ipynb` | Notebook đối chứng chưa dùng lấy điểm Kaggle, lưu workspace. Có khối mã Base64 dài. |
| `kaggle_submission/smooth-two-hour-v1.ipynb` | Bản thử cục bộ ngoài chuỗi HBD, lưu workspace. |
| `Tham_khao/` | Tài liệu tham khảo của bên khác. Bản Hot Loop dùng cho kiểm thử được giữ riêng ở máy. |
| `.agents/` | Cấu hình công cụ cá nhân. |
| `starter-kit/` | Repo simulator riêng, dùng commit đã ghim trong hướng dẫn. |
| `experiments/` | Trace, fixture P2 và snapshot CMA-ES dùng cục bộ. Các manifest và biên nhận nhỏ được cho phép đã có trong Git. |
| `kaggle_api.txt` và `.env*` | Thông tin xác thực và cấu hình môi trường phải giữ tại máy. |
| Cache Python, tệp nhị phân và tệp trên 5 MB | Ngoài phạm vi phát hành. |

## Đồng bộ nhánh

Bắt đầu từ `8121c75` và chép các tệp được phép từ workspace vào checkout phát hành. Commit local đầy đủ `ac339b3` bao gồm tài liệu tham khảo nên không được đưa vào ancestry phát hành. Bản công khai trước đó giữ nguyên. Các cập nhật tiếp theo dùng fast-forward cho nhánh phát triển và merge commit cho `main`.
