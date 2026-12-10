# Áp suất quạt trung gian trên v6 Rule

**Giả thuyết và đối chứng.** Đề xuất một điểm áp suất trung gian của v9 có thể giảm điện quạt trên v6 Rule. A là mã của v6 Rule Version 2, bài #59612289 đạt 0.00941. B dùng A và thêm đúng đề xuất áp suất v9. Phép so là B−A. Điểm 0.00943 của v9 đến từ một bài nộp chạy trên v3 CMA. [Đối chứng Kaggle](https://www.kaggle.com/code/tantranmanh/smart-buildings-v6-rule?scriptVersionId=380435058) · [Phiếu v9](fan-pressure.md)

**Thiết kế đã khóa.** Ca Denver 6 có preflush, Fairbanks 8 có tải quạt và Phoenix 4 là đối chứng nóng. Ba ca train công khai có trọng số bằng nhau và đều dùng seed hiện diện 72001, bước 300 giây. B thử điểm giữa trong 732 bước, sau đó A và B dùng cùng v6 Rule đến mốc hồi phục chung. Giữ quy tắc preflush và chốt Phoenix xuyên suốt. Chỉ nộp khi điện quạt và điểm giảm, đã hồi phục, có lệnh thật dưới tải, đạt parity và tiện nghi trong dung sai ở từng ca. [Manifest khóa trước lượt chấm](../../experiments/energy/v6-fan-pressure/manifest.json)

| Ngày | Ứng viên và phép thử | Kết quả và nguồn |
|---|---|---|
| 2026-12-10 | Khóa ca, mốc hồi phục và điều kiện nộp | Commit `8df522e`. |
| 2026-12-10 | Pilot B−A, ba cặp, mốc chấm 1152 bước | 23 bước có lệnh điểm giữa dưới tải. Trung bình −0,176408 kWh điện quạt/ca, −0,0298634 chi phí điện và gas/ca, −1,41098e−06 điểm chính thức/bước. Trượt vì vượt dung sai tiện nghi. [Báo cáo từng cặp](../../reports/energy/v6_fan_pressure_pilot.md) |

**Quyết định.** Dừng trước khi nộp Kaggle. Fairbanks tăng phạt tiện nghi trong ca +1,83541e−09 điểm/bước và trong giờ có người +1,84725e−09 điểm/bước so với dung sai 1e−9. Giữ v6 Rule Version 2 ở 0.00941 làm mốc.
