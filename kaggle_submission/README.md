# Danh mục notebook HVAC

Bảng phân biệt notebook đóng gói từ source hiện tại, bản đã dùng để lấy điểm Kaggle và bản đo kỹ thuật. Điểm local và điểm Kaggle dùng các tập đánh giá khác nhau. [Tiến độ các phase](../README.md#kết-quả-từng-phase) · [Lịch sử kết quả](../docs/VERSIONS.md)

<!-- hvac-notebooks:start -->
## Notebook sinh từ controller v0–v20

| Notebook | Thay đổi | Dev (14 cặp) | Kaggle | Quyết định |
| --- | --- | ---: | ---: | --- |
| [`v0_baseline.ipynb`](v0_baseline.ipynb) | HBD nguyên bản | 0.00939262 | 0.00953 | giữ |
| [`v1_modular.ipynb`](v1_modular.ipynb) | Tách HBD thành các module | 0.00939262 | 0.00953 | giữ |
| [`v2_hot_guard.ipynb`](v2_hot_guard.ipynb) | Chốt áp suất làm mát khi trời nóng | 0.00937526 | — | giữ |
| [`v3_cma.ipynb`](v3_cma.ipynb) | Bộ tham số CMA-ES g04-06 (15 tham số) | 0.00922580 | 0.00944 | giữ |
| [`v4_last_step.ipynb`](v4_last_step.ipynb) | Tắt AHU ở bước cuối ca tiện nghi | 0.00921402 | 0.00953 | giữ |
| [`v5_tank_drain.ipynb`](v5_tank_drain.ipynb) | Hạ điểm đặt nước nóng trong giờ cuối khi van còn dư | 0.00921402 | — | loại |
| `v6` | Làm mát sớm theo quy tắc đã chấm Kaggle | 0.00904781 | 0.00941 | giữ |
| [`v7_last_step_preflush.ipynb`](v7_last_step_preflush.ipynb) | Ghép bước cuối ca và làm mát sớm | 0.00903540 | 0.00950 | loại theo điểm Kaggle public |
| [`v8_coil_hot_water.ipynb`](v8_coil_hot_water.ipynb) | Điểm đặt nước nóng 4C theo tải coil | — | 0.00944 | giữ làm đối chiếu |
| [`v9_fan_pressure.ipynb`](v9_fan_pressure.ipynb) | Áp suất quạt trung gian | — | 0.00943 | giữ làm biến thể v3 |
| `v20` | Chốt v6_preflush làm nền cho CMA-ES lượt 3 | — | — | dùng làm nền T6 |

Điểm Kaggle ở bảng này theo policy. v0 và v3 lấy điểm từ notebook HBD đã nộp tương đương. v1 kế thừa điểm của v0. Dấu — biểu thị chưa có điểm trên tập tương ứng.
<!-- hvac-notebooks:end -->

## Các bản HBD đã dùng làm đối chứng hoặc nộp thử

| Notebook | Thay đổi hoặc vai trò | Kết quả |
| --- | --- | --- |
| [`energy-hbd.ipynb`](energy-hbd.ipynb) | Đóng gói HBD nguyên bản của nmindui để lấy mốc so sánh. Là đối chứng của notebook v0 mới. | Kaggle **0.00953**. [Chấm HBD](../reports/energy/e1-dev.md) |
| [`energy-hbd-cma.ipynb`](energy-hbd-cma.ipynb) | Ghép chốt Phoenix với 15 tham số CMA-ES `g04-06`. Đây là bản đã có điểm Kaggle của v3. | Dev **0.00922580** trên 14 cặp. Kaggle **0.00944**. [Chấm v3](../reports/versions/v3.md) |
| [`energy-hbd-e4.ipynb`](energy-hbd-e4.ipynb) | Điều chỉnh biên tiện nghi theo sai số dự báo. | Kaggle **0.00955**. Dừng nhánh E4. [Lịch sử thử nghiệm](../docs/VERSIONS.md#đã-thử-và-loại) |
| `energy-hbd-p6.ipynb` (lưu tại máy) | Ghép mô hình nhận biết phòng trống P6 với HBD. Khác bản P6 trên nền ColdTank bên dưới. | Kaggle **0.00954**. Dừng ghép vào HBD. [Lịch sử thử nghiệm](../docs/VERSIONS.md#đã-thử-và-loại) |

## Notebook từ các phase nghiên cứu trước

| Notebook | Thay đổi hoặc vai trò | Kết quả |
| --- | --- | --- |
| `neurips_2026_smart_buildings_hybrid_p5.ipynb` (lưu tại máy) | Gói controller Hybrid P5 đã khóa `reheat_mode=binary`. | Khớp source của lượt Kaggle **0.05893**. [Báo cáo nộp](../reports/submission/final.md) |
| `machine-learning.ipynb` (lưu tại máy) | Bản người dùng cung cấp từ lượt nộp tên `Machine learning - Version 2`, có source khớp Hybrid P5 ở dòng trên. | Cùng lượt Kaggle **0.05893**. [Xác minh SHA-256](../reports/full_implementation_report.md#kết-quả-kaggle-và-cách-diễn-giải) |
| [`occupancy-p0.ipynb`](occupancy-p0.ipynb) | Gói ColdTank làm nền Round 2 trước khi thêm nhận biết phòng trống. | Kaggle **0.00984**. [Báo cáo P0](../reports/occupancy/p0.md) |
| [`occupancy-v1.ipynb`](occupancy-v1.ipynb) | Gói P6 trên nền ColdTank, nới dải nhiệt 1,5 K đến 19:00 ở phòng được nhận diện trống. | D5 giảm **0,211%** qua 30 cặp. Kaggle **0.00980**. [Báo cáo P6](../reports/occupancy/p6.md) |
| [`hot-loop-flow-weighted-return-v1.ipynb`](hot-loop-flow-weighted-return-v1.ipynb) | Ước lượng nhiệt độ gió hồi theo lưu lượng từng phòng, giới hạn hiệu chỉnh ±1 K. | Kaggle **0.01002**, so với mốc Hot Loop **0.01001** đã ghi nhận. [Báo cáo](../reports/controllers/hot_loop_research_methods.md) |
| `smooth-two-hour-v1.ipynb` (lưu tại máy) | Giữ nhiệt bồn tối đa 2 giờ sau lần cần sưởi, rồi yêu cầu 310 K. | Giảm **5,30%** trên 3 cặp local 30 ngày so với Hot Loop. [Báo cáo](../reports/occupancy/smooth_two_hour_30d/README.md) |
| `smart_buildings_kaggle_cpu_benchmark.ipynb` (lưu tại máy) | Chạy một ca Hybrid P5 để đo tốc độ máy Kaggle CPU. | Thời gian mỗi bước giảm **7,86%** trên một ca so với máy cục bộ. [Báo cáo đo CPU](../reports/research_iteration_2/kaggle_cpu_benchmark/report.md) |
| `neurips_2026_smart_buildings_pid_water.ipynb` (lưu tại máy) | Nhúng PID Water chính thức ở phiên bản starter kit đã khóa để đối chứng trên Kaggle. | Khớp **17.280 lệnh** offline. Chưa có điểm Kaggle. [Báo cáo R8.4](../reports/research_iteration_2/r8_4/preparation.md) |

## Chạy notebook trên Kaggle

Gắn bộ dữ liệu cuộc thi và chạy các ô theo thứ tự. Các bản HBD đã nhúng controller trong notebook. Vai trò và điểm của các bản lưu tại máy được giữ trong danh mục để đối chiếu lịch sử. [Manifest phát hành](../reports/repo/publish_manifest.md)
