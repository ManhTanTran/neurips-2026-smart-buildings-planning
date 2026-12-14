# R3.3 — Chuẩn bị kiểm tra phép tổng hợp nhu cầu AHU

Mã thử nghiệm tách khỏi starter kit. Nó thay tín hiệu nhu cầu đưa vào bộ chọn chế độ của P5. Các phép tính SAT, áp suất, damper và nước nóng phía sau vẫn dùng logic P5.

| Phép tổng hợp | Tín hiệu |
|---|---|
| Mean | Trung bình các zone của AHU. Dùng làm đối chứng. |
| Max | Zone có nhu cầu lớn nhất. |
| P90 | Phân vị 90 theo nhu cầu zone. |
| Capacity-weighted | Trung bình có trọng số theo proxy công suất gió của VAV. Nếu thiếu trọng số hợp lệ, dùng mean và đếm số lần fallback. |
| Top quartile | Trung bình nhóm 25% zone có nhu cầu cao nhất, làm tròn lên. |
| Mean/P90 blend | Trộn mean và P90 theo tỷ lệ 1:1. |

Tổng hợp riêng cho nhu cầu sưởi và làm lạnh theo mapping runtime. Proxy công suất gió là setpoint trong metadata, không phải phép đo lưu lượng.

**Kiểm tra đã đạt:** 13 test về semantics, dữ liệu trọng số thiếu/sai, mapping nhiều AHU và hai vector action giống bản P5 mean qua chuỗi quan sát đổi nóng/lạnh. Chưa chạy 40 lượt D2 của R3.3. Bước đó chờ R2 khóa controller nền.

[Mã thử nghiệm](../../../research/controllers/tail_aware_ahu.py)

## Tiền kiểm trên dữ liệu thật

Đã kiểm 8 cặp D2 theo checksum của split và receipt, năm biến thể cùng controller P5 mean trong manifest tiền kiểm. Bộ kiểm thử R3.3 và entrypoint đạt 18 test.

Replay offline đã xác nhận trên hai trace P6 `building_train_8/denver_6` (30 zone, 3 AHU) và `building_train_2/denver_8` (85 zone, 9 AHU). Cả 17.280 action của P5 khớp trace đã lưu. Biến thể mean khớp P5 ở mọi bước và tất cả biến thể đạt kiểm tra shape, giá trị hữu hạn và giới hạn.

Trên hai trace, max đổi action ở 15.371/17.280 bước, P90 ở 12.960 bước, top quartile ở 13.298 bước và mean/P90 blend ở 12.240 bước. Capacity-weighted không đổi action ở bước nào và không kích hoạt fallback. Kiểm tra trực tiếp trường `VAV_*_supply_air_flowrate_setpoint` cho thấy ở mọi bước, các VAV của cùng AHU có cùng setpoint. Trọng số bằng nhau làm kết quả trùng mean trên hai trace này.

Replay dùng quan sát đã ghi, nên số bước đổi action chỉ chứng minh hành vi của biến thể trên đầu vào giống nhau. Chưa có kết luận về điểm số, capacity ở các topology khác hoặc 40 episode D2. [Kết quả replay](offline_action_replay.json)

Tám cấu hình D2 đã khóa đều dùng `vav_max_air_flowrate = 2.0` làm tham số chung cho VAV. Mã nguồn starter kit tạo mỗi VAV với tham số đó, và trường `supply_air_flowrate_setpoint` quan sát trực tiếp `max_air_flow_rate`. Vì vậy trên D2, trọng số này không phân biệt zone. Kết quả hai replay theo P6 cho thấy hành vi này có thể làm biến thể capacity-weighted trùng mean. Đây là cơ sở kiểm tra điều kiện dừng của riêng biến thể trọng số theo kế hoạch trước khi chạy D2.

## Quyết định trước D2

**STOP riêng biến thể `capacity_weighted`** vì trọng số không phân biệt các VAV của cùng AHU trong cả tám ca D2 đã khóa. Runner xác minh SHA config, receipt kịch bản và mã nguồn starter kit trước khi áp dụng STOP. Bốn phép tổng hợp còn lại tiếp tục vào sàng lọc. [Biên bản nguồn và config](d2_uniform_capacity.json)

## Kết quả D2 tại Atlanta 4

Trên `building_0700/atlanta_4`, tổng hợp theo max làm độ lớn của khoản phạt comfort giảm 10,25%. Chi phí năng lượng chuẩn hóa tăng 12,27% và carbon chuẩn hóa tăng 12,21%. Điểm tổng giảm từ `0.07723` xuống `0.07701`. Mức cải thiện của một ca chưa đủ để quyết định gate D2. [Bảng tiến độ D2](../r3_gate/progress.md)

Trên `building_0701/atlanta_4`, max giảm điểm 8,22% và số lần AHU đảo chiều nhanh giảm từ 12.633 xuống 8.010. P90, trung bình nhóm 25% zone có nhu cầu cao nhất và tổ hợp mean/P90 giảm điểm lần lượt 5,52%, 5,57% và 3,19%. Cả bốn biến thể giảm số lần đảo chiều nhanh trên ca này. Quyết định sàng lọc dùng đủ tám ca D2.
