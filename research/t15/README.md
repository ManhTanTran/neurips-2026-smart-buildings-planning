# T15 · Thử từng can thiệp trên HBD

[Báo cáo cùng chín bảng](../../reports/tracks/t15.md) lưu kết luận giai đoạn 1 ở nhánh track/t15, commit 1bc89cd. M1 và M3 làm điểm tăng. O dùng nhãn tương lai, chỉ làm đối chứng.

- [Khóa SHA-256](sha256.json) bao phủ các biên nhận còn trong thư mục results. Phụ lục B của [kế hoạch](../../docs/refactor_plan.md#ma-bam) ghi nguồn dữ liệu để ngoài kho. Khóa đầy đủ ở t15/sha256.json của 1bc89cd.
- [Các can thiệp](policy.py) nhận lớp nền, lớp T11 và bộ điều phối qua tham số. Không có nền mặc định. [Kiểm thử giao diện](../../tests/hvac/test_t15_offline.py) dùng v6 thay thế trên quan sát giả, không tái hiện phép đo lịch sử.
- [Bộ đọc](receipts.py) và [công cụ lập bảng](report.py) cần các ZIP đối chứng và NPZ gốc dưới experiments/t15/references và experiments/t15/results/recovery. Chạy python -m research.t15.report từ gốc để xuất sang experiments/t15/reports khi có dữ liệu.
- Không nhập gói chạy, notebook nhúng, trình tạo nền và mã điều phối cần phiên bản đã gỡ vì giấy phép chưa xác minh. Không dùng kết quả T15 để xếp hạng bản chính.
