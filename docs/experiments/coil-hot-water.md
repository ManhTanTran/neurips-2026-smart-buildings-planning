# V3 CMA + nước nóng theo tải coil

Công thức 4C chọn điểm đặt theo tải coil có thể giảm gas sau khi tính lượng nhiệt còn trong bồn. Đối chứng là `energy-hbd-cma.ipynb`, điểm Kaggle **0.00944**.

| Ngày | Phép thử | Kết quả |
|---|---|---|
| 10/12/2026 | Khóa hai ca train và tiêu chí | Atlanta để đo đáp ứng vật lý khi sưởi, Phoenix để phát hiện hồi quy khi làm mát. [Manifest pilot](../../experiments/energy/coil-hot-water/manifest.json) |
| 10/12/2026 | Pilot vòng kín, 1.440 bước mỗi lượt | Atlanta có 280 bước đáp ứng khi bơm chạy. Gas 733,577 → 725,262 kWh, phạt tiện nghi đạt ngưỡng. Điểm ghép cặp 0,006156108 → 0,006148836. [Báo cáo pilot](../../reports/energy/coil_hot_water_pilot.md) |
| 10/12/2026 | Đóng gói v8 và tạo Kaggle Version 1 | Lệnh notebook khớp từng byte qua 1.440 bước Atlanta, gồm 332 bước đổi lệnh dưới tải. [Notebook Kaggle](https://www.kaggle.com/code/tantranmanh/smart-buildings-v8-coil-hot-water) |
| 10/12/2026 | Nộp Kaggle Version 1 | Kaggle tiếp nhận đúng một bài nộp **#59613608**. [Phiên bản đã nộp](https://www.kaggle.com/code/tantranmanh/smart-buildings-v8-coil-hot-water?scriptVersionId=380447600) |

**Đạt pilot, chờ chấm Kaggle.** Điểm đối chiếu của v3 CMA là 0.00944.
