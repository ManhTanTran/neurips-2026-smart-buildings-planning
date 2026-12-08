# R6.2 — Fit và kiểm định mô hình nhiệt

**Kết quả: STOP tại gate dự báo.** Đã fit mô hình RC bậc một có ba hệ số trao đổi nhiệt không âm, có giới hạn và một intercept. Train trên 968.400 và 930.240 dòng zone của hai fold. Mỗi horizon chỉ lấy trạng thái zone thật tại điểm bắt đầu rồi đưa lại trạng thái dự báo vào mô hình. Nhiệt ngoài, nhiệt gió/nước, lưu lượng AHU và action trong các bước tiếp theo được replay từ log để đo dự báo ngoại tuyến.

### MAE dự báo 30 phút

| Fold | Persistence | Ridge | HGB | RC bị chặn | Gate RC |
|---|---:|---:|---:|---:|---|
| Tòa nhà `building_train_4` | 0,3267 K | 0,7354 K | 0,8356 K | 0,8003 K | STOP |
| Trạm `fairbanks` | 0,7640 K | 2,9343 K | 1,0337 K | 2,9343 K | STOP |

RC giữ được miền vật lý đã kiểm ở 30 phút, nhưng sai số cao hơn persistence ở cả hai fold. Ba test đã đạt cho giới hạn hệ số, truy hồi bằng trạng thái dự báo thay cho zone temperature tương lai, và khả năng chặn khi một fold trượt. Fit và đánh giá mất khoảng 33 giây với một thread.

Ridge và HGB trong bảng được fit lại trên cùng bộ feature vật lý của R6 và cùng hai fold mới. Báo cáo JSON cũng tính lại từ CSV lịch sử P6 rằng HGB khi đó thua persistence ở 6 bước trên cả hai fold cũ. Hai phép so sánh có feature và fold khác nhau. Kết quả hiện tại chưa qua yêu cầu giảm MAE tối thiểu 5% so với persistence và Ridge, ngay cả với forcing replay.

### R6.3 — Quyết định

**STOP theo gate.** Không mở lượt MPC vòng kín D4. Controller dựa trên quy tắc vẫn là mốc của nhánh chính. Số episode simulator mới trong R6.2/R6.3 là 0.

- [Tham số, gate và provenance](results.json)
- [MAE/RMSE từng ca ở 1, 3, 6, 12 và 24 bước](rollout_metrics.csv)
