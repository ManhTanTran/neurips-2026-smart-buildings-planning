# Nhiệt độ gió cấp trung gian sau preflush của v6 Rule

**Giả thuyết.** Một mức nhiệt độ gió cấp giữa hai nấc gốc có thể cải thiện chi phí vận hành trên AHU đã làm mát bằng gió ngoài trước ca. Đối chứng A là v6 Rule Version 2, bài #59612289 đạt **0.00941**. B chỉ thêm 9 trung điểm SAT theo quy tắc đã khóa. [Kaggle Version 2](https://www.kaggle.com/code/tantranmanh/smart-buildings-v6-rule?scriptVersionId=380435058)

**Thiết kế.** Khóa cửa sổ theo từng AHU, từ sau lệnh preflush thực tế tới trước 09:00 cùng ca. Dùng Denver 6 và Phoenix 8 có kích hoạt, Phoenix 4 làm đối chứng, seed 72001 cho cả ba. Bật thay đổi trong 864 bước đầu pilot, sau đó chạy cả hai nhánh đến một mốc hồi phục chung. [Manifest sàng lọc](../../experiments/energy/v6-sat-midpoint/screen-manifest.json) · [Manifest pilot](../../experiments/energy/v6-sat-midpoint/pilot-manifest.json)

| Ngày | Phép thử | Kết quả |
|---|---|---|
| 10/12/2026 | Kiểm nguồn và phát lại lệnh từ trace v6 thật | Đủ tải ở 49 bước, lệnh cuối đổi ở 44 bước. Denver 43, Phoenix 8 một, Phoenix 4 bằng 0. Kiểm tra B tắt và reset đều khớp từng byte. [Kết quả sàng lọc](../../experiments/energy/v6-sat-midpoint/screen-results.json) |
| 10/12/2026 | Pilot vòng kín B−A, ba cặp, 1.152 bước/ca | A/B cùng hồi phục. B dùng trung điểm dưới tải ở 33 bước Denver và một bước Phoenix 8. Điểm trung bình tăng +1,27804e−7 điểm/bước. Phoenix 4 khớp lệnh từng byte. [Báo cáo](../../reports/energy/v6_sat_midpoint.md) · [Số đo](../../experiments/energy/v6-sat-midpoint/pilot-results.json) |

**Quyết định.** Dừng trước khi nộp Kaggle. Denver vượt dung sai tiện nghi có người 1e−9 điểm/bước với mức tăng +1,35809e−7. Điểm trung bình sau hồi phục tăng.
