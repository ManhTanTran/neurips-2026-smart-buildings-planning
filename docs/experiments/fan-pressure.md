# Áp suất quạt trung gian trên v3 CMA

**Giả thuyết và đối chứng.** Giữa hai nấc áp suất quạt có thể có điểm vận hành tiết kiệm điện hơn mà vẫn giữ tiện nghi. A là [notebook v3 CMA](../../kaggle_submission/energy-hbd-cma.ipynb), bộ `g04-06`, điểm Kaggle 0.00944.

| Ngày | Ứng viên và phép thử | Kết quả và nguồn |
|---|---|---|
| 2026-12-10 | V3 CMA thêm một ứng viên áp suất trung gian, giữ chốt Phoenix. Pilot ghép cặp Atlanta, Fairbanks, Phoenix. | Đã khóa [manifest](../../experiments/energy/fan-pressure/manifest.json) trước khi chạy. |
| 2026-12-10 | Pilot vòng kín, mỗi ca 1.512 bước | Đạt. Điện quạt B − A là −0,034331 kWh tại Atlanta, −1,375838 kWh tại Fairbanks và −0,212295 kWh tại Phoenix. Điểm trung bình giảm 0,0353%, tiện nghi từng ca trong dung sai. [Báo cáo pilot](../../reports/energy/fan_pressure_pilot.md) |
| 2026-12-10 | Đóng gói v9, Kaggle Version 1 | Notebook khớp từng byte qua 4.536 bước, gồm 69 bước dùng điểm giữa. Reset và action spec đạt. Thời gian 0,892–0,993 ms/lệnh. [Notebook](../../kaggle_submission/v9_fan_pressure.ipynb) · [Kiểm tra và SHA-256](../../experiments/energy/fan-pressure/package.json) · [Kaggle Version 1](https://www.kaggle.com/code/tantranmanh/smart-buildings-v9-fan-pressure) |
| 2026-12-10 | Đối chiếu lịch sử và hạn mức | Chưa có bài nộp v9 trong 24 bản ghi. Kaggle báo 0 lượt còn lại trong ngày UTC. |
| 2026-12-10 | Nộp Kaggle Version 1 | Kaggle đã nhận bài **#59625098** lúc 07:01 giờ Việt Nam. [Phiên bản đã nộp](https://www.kaggle.com/code/tantranmanh/smart-buildings-v9-fan-pressure?scriptVersionId=380540428) |
| 2026-12-10 | Kaggle chấm xong Version 1 | Bài **#59625098** đạt **0.00943**, giảm 0.00001 (0,106%) so với v3 CMA 0.00944. [Bài nộp](https://www.kaggle.com/code/tantranmanh/smart-buildings-v9-fan-pressure?scriptVersionId=380540428) |

**Đạt pilot và cải thiện điểm Kaggle so với v3 CMA.** Giữ v9 làm biến thể v3 đã chấm.

[Thử cùng logic áp suất trên nền v6 Rule](v6-fan-pressure.md).
