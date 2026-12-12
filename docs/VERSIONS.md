# Lịch sử phiên bản HVAC

<!-- Sinh tự động từ hvac/versions.json bằng python -m tools.update_versions. -->

| Bản | Thay đổi | Screen | Δ screen | Dev | Δ dev | Kaggle | Quyết định | Báo cáo |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `v0` | HBD nguyên bản | 0.00765182 | -1.849% | 0.00939262 | +0.275% so với ColdTank | 0.00953 | giữ | [Chi tiết](../reports/versions/v0.md) |
| `v1` | Tách HBD thành các module | 0.00765182 | +0.000% | 0.00939262 | +0.000% | 0.00953 | giữ | [Chi tiết](../reports/versions/v1.md) |
| `v2` | Chốt áp suất làm mát khi trời nóng | — | — | 0.00937526 | -0.185% | — | giữ | [Chi tiết](../reports/versions/v2.md) |
| `v3` | Bộ tham số CMA-ES g04-06 (15 tham số) | 0.00759552 | — | 0.00922580 | -1.594% | 0.00944 | giữ | [Chi tiết](../reports/versions/v3.md) |
| `v4` | Tắt AHU ở bước cuối ca tiện nghi | 0.00757927 | -0.214% | 0.00921402 | -0.128% | 0.00953 | giữ | [Chi tiết](../reports/versions/v4.md) |
| `v5` | Hạ điểm đặt nước nóng trong giờ cuối khi van còn dư | 0.00757927 | +0.000% | 0.00921402 | +0.000014% | — | loại | [Chi tiết](../reports/versions/v5.md) |
| `v6` | Làm mát sớm theo quy tắc đã chấm Kaggle | 0.00756952 | -0.129% | 0.00904781 | -1.804% | 0.00941 | giữ | [Chi tiết](../reports/versions/v6.md) |
| `v7` | Ghép bước cuối ca và làm mát sớm | 0.00755255 | -0.352% | 0.00903540 | -1.939% | 0.00950 | loại theo điểm Kaggle public | [Chi tiết](../reports/versions/v7.md) |
| `v8` | Điểm đặt nước nóng 4C theo tải coil | — | — | — | — | 0.00944 | giữ làm đối chiếu | [Chi tiết](../reports/versions/v8.md) |
| `v9` | Áp suất quạt trung gian | — | — | — | — | 0.00943 | giữ làm biến thể v3 | [Chi tiết](../reports/versions/v9.md) |
| `v20` | Chốt v6_preflush làm nền cho CMA-ES lượt 3 | — | — | — | — | — | dùng làm nền T6 | [Chi tiết](../reports/versions/v20.md) |

Screen gồm 5 cặp, 1.440 bước mỗi lượt, seed 72001. Dev gồm 14 cặp, 8.640 bước mỗi lượt, seed 71004. Các thay đổi của v4 và v5 tính so với phiên bản cha. Điểm càng thấp càng tốt.

## Đã thử và loại

| Nhánh | Kết quả | Kaggle | Nguồn |
| --- | --- | ---: | --- |
| E2 · Khởi động muộn | ColdTank +9.545% trên 5 cặp screen. Biến thể HBD +9.53% ở Fairbanks và +3.24% ở Phoenix trên 2 cặp thử nhanh. | — | [Chi tiết](../reports/energy/e2.md) |
| E2b · Làm ấm từ từ đêm lạnh | Fairbanks +10.70% trên 1 cặp thử nhanh. | — | [Chi tiết](../docs/score_improvement_plan.md) |
| E3 · Làm mát đêm | Không kích hoạt trên 2 cặp thử nhanh. | — | [Chi tiết](../docs/score_improvement_plan.md) |
| E4 · Biên tiện nghi thích nghi | Nộp thử trên Kaggle. | 0.00955 | [Chi tiết](../docs/score_improvement_plan.md) |
| P6 · Nhận biết phòng trống | Nộp thử trên Kaggle. | 0.00954 | [Chi tiết](../docs/score_improvement_plan.md) |

**Tốt nhất trong các policy đã đăng ký ở bảng trên** · `v6` đạt **0.00941** trên Kaggle.
