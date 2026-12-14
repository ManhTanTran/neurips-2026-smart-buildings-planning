# R2.2 — Đối chứng PID Water và runner chung

**Kết quả: PASS, 3/3 lượt khôi phục trace PID Water hợp lệ.**

- Runner `research/controllers/evaluate_iteration2.py` dùng official evaluator trên commit đã ghim. Manifest khóa các cặp cụ thể và SHA-256 của nguồn, lockfile, cấu hình và dữ liệu kịch bản. Mỗi attempt có log riêng. Resume bỏ qua lượt đã hợp lệ sau khi kiểm tra lại độ dài, nội dung và SHA-256.
- Smoke trên topology 30 zone và 85 zone với cả PID Water và P5 đã qua 4/4 lượt 12 bước. Gọi lại runner tái sử dụng đủ bốn lượt. Ba test runner đạt, gồm tái lập điểm **0.05787** trên 30 dữ liệu lịch sử bằng scorer chính thức, chặn lượt thiếu bước và phát hiện artifact bị sửa.
- Chạy mới PID Water trên `building_train_1/fairbanks_1`, `building_train_8/fairbanks_8` và `building_0500/minneapolis_1`, hai worker, mỗi cặp 8.640 bước. Hai ca Fairbanks có điểm P2 để đối chiếu. Seed 500 bổ sung đối chứng mới. Không lấy trung bình ba ca này để thay số lịch sử 30 ca.
- Hai test đơn vị của bản nháp Per-Zone PI đã đạt. Kết quả đó chưa đánh giá điểm controller hoặc khả năng chạy đủ 30 cặp ở R2.3.

| Kịch bản PID Water | Trạng thái | Reward | Điểm |
|---|---|---:|---:|
| `building_train_8/fairbanks_8` | 8.640 bước hợp lệ, khớp reward lưu ở P2 | -962.6514144052053 | 0.11141798777838025 |
| `building_train_1/fairbanks_1` | 8.640 bước hợp lệ, khớp reward lưu ở P2 | -2607.412790940667 | 0.301783887840355 |
| `building_0500/minneapolis_1` | 8.640 bước hợp lệ, đối chứng mới | | 0.17876127039332157 |

Điểm P5 trong ca seed 500 là **0.15956**, thấp hơn PID Water **0.17876** khoảng **10,74%** trên đúng cặp này. Hai ca Fairbanks tái lập chính xác reward P2. Các số này chỉ dùng chẩn đoán ba ca đã chọn, không thay kết quả 30 public pairs hay grouped holdout.

Đã chạy validator trên cả ba lượt đủ 8.640 bước và kiểm checksum của summary, timeseries, reward components và AHU log. Lượt seed 500 mất 3.387 giây, chậm hơn dự trù dựa trên lịch sử P5. R2.3 đã mở chấm 30 cặp D0 với hai worker.

[Kết quả đối chiếu và checksum](results.json)
