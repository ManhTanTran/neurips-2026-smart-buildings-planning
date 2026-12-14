# Lịch sử các phase

Kết quả các giai đoạn trước dòng controller HBD hiện tại. [Về README](../README.md)

## Kết quả từng phase

### Lộ trình triển khai P1–P8

| Phase | Làm gì | Kết quả |
| --- | --- | --- |
| P1 · Kiểm kê dữ liệu | Kiểm tra kịch bản, topology, thời tiết và giao diện simulator. | Khóa tập 30 cặp public, mỗi cặp 8.640 bước, với tòa từ 30 đến 85 phòng. [EDA](../reports/eda/report.md) |
| P2 · Bộ điều khiển đối chứng | Chấm 5 bộ điều khiển chuẩn trên 30 cặp public. | Hoàn tất 150 lượt. PID Water có điểm thấp nhất trong nhóm chuẩn, **0.05787**. [Báo cáo](../reports/baselines/baseline-reference-30x8640-v1.md) |
| P3 · Đặc trưng và giao diện | Đọc quan sát theo tên trường và ánh xạ lệnh theo `action_spec`. | Kiểm tra xử lý số phòng và AHU thay đổi theo tòa. [Kế hoạch triển khai](archive/implementation_plan.md) |
| P4 · Hybrid HVAC | Ghép điều khiển AHU, từng phòng và nước nóng. | **0.04653** trên 30 cặp public. Qua kiểm định theo nhóm tòa và thời tiết M4. [Chấm P4](../reports/controllers/hybrid-p4-v1.md) · [Holdout M4](../reports/controllers/hybrid-m4-grouped-holdout-v1.md) |
| P5 · Tinh chỉnh Hybrid | Chấm các cấu hình và khóa `reheat_mode=binary`. | **0.04311** trên 30 cặp public, giảm **7,36%** so với P4. [Báo cáo](../reports/tuning/hybrid-p5-v1.md) |
| P6 · Mô hình nhiệt | Thu 259.200 bước từ 30 lượt và đánh giá Ridge/HGB theo nhóm tòa, thời tiết. | HGB dự báo một bước tốt hơn đối chứng, nhưng trượt điều kiện dự báo 6 bước. [Báo cáo](../reports/model/dynamics_validation.md) |
| P7 · Quyết định MPC | Dùng kiểm định P6 để quyết định có tích hợp MPC. | Dừng hướng MPC và giữ Hybrid P5. [Báo cáo](../reports/generalization.md) |
| P8 · Đóng gói Kaggle | Nhúng Hybrid P5 vào notebook và xác minh lệnh trên 8 kịch bản. | Lượt Kaggle Hybrid P5 đạt **0.05893**. [Báo cáo](../reports/submission/final.md) |

[Tổng kết lộ trình P1–P8 và giới hạn các phép so sánh](../reports/full_implementation_report.md)

### Research Iteration 2 · R0–R8

| Phase | Làm gì | Kết quả |
| --- | --- | --- |
| R0 · Khóa môi trường | Ghim starter kit, Python 3.12.13 và các tập kiểm thử. | 42 test đạt. Sinh và xác minh 56 kịch bản D2–D4. [Báo cáo](../reports/research_iteration_2/r0_2/report.md) |
| R1 · Phân tích ca yếu | Bóc tách tiện nghi, năng lượng và lịch chạy trên 15 trace. | Xác định các giả thuyết cho điều phối AHU, khởi động và reset lệnh. [Báo cáo](../reports/research_iteration_2/r1_2/report.md) |
| R2 · Khóa đối chứng | Chấm Hybrid P5, PID Water và hai biến thể PI trên 12 cặp D3. | Giữ P5 với **0.05251**, so với PID Water **0.05780** và PI **0.05676**. [Báo cáo](../reports/research_iteration_2/r2_5/benchmark.md) |
| R3 · Điều khiển theo phòng | Chấm PI có anti-windup và các cách gộp tải AHU trong 216 lượt. | PI giảm **21,74%** trên D4, nhưng P90 D3 tăng **10,00%** và vượt ngưỡng **5%**. Giữ P5. [Gate D3](../reports/research_iteration_2/r3_gate/d3_gate.md) · [Chấm D4](../reports/research_iteration_2/r3_gate/d4_progress.md) |
| R4 · Lịch và xu hướng nhiệt | Thử khởi động sớm, setback và đón trước xu hướng trong 32 lượt D2. | Khởi động sớm tốt nhất, giảm **1,41%**. Dừng tại D2 với ngưỡng giảm **5%**. [Báo cáo](../reports/research_iteration_2/r4/d2_gate.md) |
| R5 · Reset lệnh HVAC | Thử reset nhiệt gió cấp, áp suất và nước nóng trong 32 lượt D2. | Reset nước nóng giảm **0,023%**. Dừng tại D2. [Báo cáo](../reports/research_iteration_2/r5/d2_gate.md) |
| R6 · Mô hình RC | So dự báo nhiệt độ 30 phút với mốc giữ nguyên nhiệt độ. | Mô hình thua đối chứng ở cả hai nhóm kiểm định. Dừng trước MPC vòng kín. [Báo cáo](../reports/research_iteration_2/r6_2/report.md) |
| R7 · Residual PPO | Huấn luyện 100.000 transition và kiểm tra trên D3. | Seed tốt nhất giảm **0,66%**. Pilot dừng tại D3. [Báo cáo](../reports/research_iteration_2/r7_4/d3_gate.md) |
| R8 · Đánh giá cuối | Khóa 30 ca D5 và kiểm tra notebook PID Water đối chứng. | Dừng D5 sau **15/30 ca** theo yêu cầu. PID Water khớp **17.280 lệnh** offline, chưa có điểm Kaggle. [Báo cáo từng phase](../reports/research_iteration_2/phase_results_at_stop.md) |

[Kế hoạch R0–R8](archive/research_iteration_2_plan.md) · [Chiến lược chia tập](archive/research_iteration_2_experiment_strategy.md) · [Lộ trình kiến thức](archive/research_iteration_2_learning_roadmap.md)

### Nghiên cứu nhận biết phòng trống · P0–P6

| Phase | Làm gì | Kết quả |
| --- | --- | --- |
| P0 · ColdTank | Khóa đối chứng Round 2. | Kaggle **0.00984**. [Báo cáo](../reports/occupancy/p0.md) |
| P1 · Bộ ghi quan sát | Ghi cảm biến, hành động và nhãn người từng phòng. | Qua **6/6 kiểm thử** và xác minh tổng người quan sát trễ một bước. [Báo cáo](../reports/occupancy/p1.md) |
| P2 · Dữ liệu có nhãn | Sinh lượt mô phỏng 7 ngày qua năm khí hậu. | Xác minh **100 lượt** đầu tiên, gồm 80 lượt huấn luyện và 20 lượt chọn mô hình. [Báo cáo](../reports/occupancy/p2.md) |
| P3 · Nhận biết phòng trống | So các mô hình và mở rộng tập huấn luyện. | Mức phủ cao nhất khi bỏ điều kiện lợi ích đạt **0,095%**, dưới mục tiêu **50%**. [Báo cáo](../reports/occupancy/p3_expanded.md) |
| P4 · Nới dải nhiệt | Thử nới nhiệt độ ở phòng được nhận diện trống. | Trên năm khí hậu, các mức nới chưa cùng đạt ngưỡng tiết kiệm và giới hạn phạt tiện nghi. [Báo cáo](../reports/occupancy/p4_5.md) |
| P5 · Xác nhận D5 | Chấm nới **1,5 K** đến 19:00. | Điểm giảm **0,211%** trên **30 cặp** D5. [Báo cáo](../reports/occupancy/p5_2.md) |
| P6 · Đóng gói Kaggle | Nhúng mô hình và ngưỡng đã khóa. | Kaggle **0.00980**, so với P0 **0.00984**. [Báo cáo](../reports/occupancy/p6.md) |

[Kế hoạch nhận biết phòng trống](archive/occupancy_inference_plan.md) · [Danh mục notebook](../kaggle_submission/README.md)

## Tái lập P4 và giới hạn kiểm định

To resume/reproduce the official P4.5 run (30 pairs × 8,640 steps; one worker is recommended for memory use), use the Python 3.12 environment from the manifest:

```powershell
python research/controllers/run_hybrid.py --manifest experiments/controllers/hybrid-p4-v1/manifest.json --run-dir experiments/controllers/hybrid-p4-v1 --workers 1
```

The runner skips validated episodes, validates the full manifest, and invokes the official scorer only after all 30 episodes pass. It writes raw results locally under `experiments/controllers/hybrid-p4-v1/`; those large trajectories are excluded from Git. The committed report and scenario CSV preserve the aggregate result.

### Competition and validation limits

The score above uses the official equal-weight metric over the 30 public training scenario pairs. It does not establish performance on hidden evaluation, generated buildings, or held-out weather/building groups. See `reports/controllers/hybrid-p4-v1.md` and `docs/archive/experiment_strategy.md` for grouped-validation requirements and known weak cases.
