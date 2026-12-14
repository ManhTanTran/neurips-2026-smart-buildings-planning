# Giới hạn thời lượng preflush trên v6 Rule

**Giả thuyết** Giữ lần bật đầu rồi dừng ở 31 bước mỗi AHU có thể giảm điện quạt và điểm tích lũy của buổi qua hồi phục. **Đối chứng** v6 Rule Version 2 (#59612289, Kaggle 0,00941). **Phạm vi** bốn tòa train, tòa 2 và 5 giữ cho xác nhận. [Kế hoạch](../archive/ke-hoach-cai-tien-v6.md) · [Manifest](../../experiments/energy/v6-preflush-duration/manifest.json).

| Ngày | Kiểm tra | Kết quả |
|---|---|---|
| 10/12/2026 | Replay trace v6 gốc | 8 buổi, parity byte trên 780 bước mỗi buổi. Trần cắt RUN dưới tải ở tòa 1 và 4, tổng 66 lượt AHU trong 13 bước. |
| 10/12/2026 | Cặp vòng kín ngắn/đủ | 5 buổi train trên 4 tòa. Cả 3 cặp đổi lệnh đều hồi phục và gần hòa. Δ điểm từ +0,000490 đến +0,004650. d04 vượt dung sai tiện nghi. Hai ca còn lại không đổi lệnh. |
| 10/12/2026 | Chat 2 · chấm trần cố định | Tổng điểm tăng 0,0461%. Δ điểm/buổi cân bằng theo tòa +0,001314, bootstrap 95% [0; +0,003487]. Một ca vượt chốt tiện nghi, dư địa chọn đúng trên train bằng 0. [Báo cáo Chat 2](../../reports/energy/v6_preflush_rule.md). |

**Bàn giao Chat 2.** Giữ v6 Rule làm đối chứng. Dùng các cặp đã khóa để chấm trần cố định theo tòa. Ba cặp có nhãn đều tăng điểm và ca d04 vượt chốt tiện nghi, nên pilot chưa ủng hộ chuyển sang trần cố định hay mở ML. Tòa 2 và 5 chưa chạy. [Báo cáo](../../reports/energy/v6_preflush_duration.md) · [Dữ liệu và lệnh tái lập](../../experiments/energy/v6-preflush-duration/README.md) · [Bảng cặp](../../experiments/energy/v6-preflush-duration/pairs.csv) · [SHA-256](../../experiments/energy/v6-preflush-duration/artifacts.sha256).

**Quyết định Chat 2.** Dừng trần 31 bước/AHU và giữ v6 Rule chạy đủ. Chưa mở Chat 3. Tòa 2 và 5 vẫn giữ kín. [Kết quả máy đọc](../../experiments/energy/v6-preflush-rule/results.json).
