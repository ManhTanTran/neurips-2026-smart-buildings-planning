# R3.4 — Định vị nhu cầu nóng/lạnh trong cùng AHU

Đối chiếu trace `building_train_7/minneapolis_2` theo thứ tự VAV của simulator, mapping AHU của thiết bị và metadata của policy. Dùng config có checksum của kịch bản để đọc band comfort/eco. Chỉ đếm bước comfort có occupancy tổng dương.

| Controller | Nóng/lạnh xảy ra cùng bước ở bất kỳ hai zone | Nóng/lạnh xảy ra cùng bước trong ít nhất một AHU |
|---|---:|---:|
| P5 | 1.076 | 988 |
| P4 | 587 | 519 |
| PID Water | 1.077 | 1.065 |

Mỗi controller có 1.272 bước comfort với occupancy tổng dương. Với P5, riêng AHU 2 có 750 bước có ít nhất một zone thấp hơn band và ít nhất một zone cao hơn band. Kết quả xác nhận mixed demand ở cấp AHU trong ca này. Việc phối hợp reheat cần benchmark để biết có cải thiện điểm sau khi tính năng lượng và carbon.

[Kết quả theo thiết bị và hash trace](minneapolis_mixed_ahu.json)

## Bản thử nghiệm

VAV có reheat riêng, và simulator tính nhu cầu nước nóng từ reheat của từng VAV. Bản thử nghiệm giữ mode làm lạnh và setpoint hiện có của AHU. Nó chỉ mở lại reheat cho zone thiếu nhiệt ít nhất 0,5 K khi có zone khác cùng AHU đang cần lạnh. HWS bật bổ sung nếu chưa chạy, với setpoint theo thiếu nhiệt trung bình của các zone yêu cầu reheat. Đếm số bước mở reheat và số bước bật HWS bổ sung để đối chiếu với gas và carbon.

Năm test đạt trên fixture cho các trường hợp trung tính, chỉ nóng, chỉ lạnh, đối nghịch nhẹ và đối nghịch có yêu cầu reheat. Đã kiểm giới hạn action, giữ lệnh làm lạnh của AHU và reset bộ đếm. Kết quả benchmark D2 chưa có.

[Mã thử nghiệm](../../../research/controllers/mixed_demand_hybrid.py)

## Khi R2.6 chọn controller họ PID Water

Đã chuẩn bị biến thể phối hợp reheat cho PID Water, PI theo zone và PI có setback. Với AHU đang cấp lạnh, biến thể chỉ xét VAV đã có lệnh mở reheat và thiếu nhiệt ít nhất 0,5 K. Nó nâng lệnh nhiệt độ nước nóng theo thiếu hụt trung bình của các VAV này khi lệnh gốc chưa đủ, giữ lệnh AHU và VAV. Counter `extra_hws_step_count` của họ PID đếm bước có tăng lệnh nhiệt độ hoặc bật thêm HWS.

Bộ 14 kiểm thử đạt, gồm ca hỗn hợp, chỉ làm lạnh, chỉ sưởi, thiếu nhiệt dưới ngưỡng và action bounds. Đây là kết quả kiểm thử rule, chưa đo comfort, năng lượng hoặc carbon của biến thể trong simulator.

## Kết quả D2 tại Atlanta 4

Trong 8.640 bước của `building_0700/atlanta_4`, biến thể Hybrid không kích hoạt nhánh phối hợp reheat lần nào và không bật thêm HWS. Chi phí gas trong `reward_components.csv` bằng nhau ở hai lượt. Các checksum của chuỗi trạng thái, thành phần điểm và log AHU cũng khớp với Hybrid P5. Ca này xác minh rule không can thiệp khi điều kiện kích hoạt không xuất hiện. Để đo tác động khi rule kích hoạt, cần dữ liệu từ các ca còn lại.

## Kết quả D2 tại Minneapolis 4

Trên `building_0700/minneapolis_4`, rule phối hợp reheat kích hoạt ở 188/8.640 bước, gồm 119 bước bật thêm HWS. Điểm giảm từ `0.05621` xuống `0.05578` (0,76%). Khoản phạt comfort giảm 1,41%. Chi phí năng lượng chuẩn hóa tăng 0,18%, carbon chuẩn hóa tăng 1,15% và tổng trường `natural_gas_energy_cost` tăng từ 50,19452 lên 54,72782. Đây là một ca có rule kích hoạt, và gate D2 dùng đủ tám ca.

Trên `building_0601/minneapolis_4`, rule kích hoạt ở 186/8.640 bước, gồm 130 bước bật thêm HWS. Điểm giảm từ `0.05229` xuống `0.05189` (0,77%). Khoản phạt comfort giảm 1,30%, chi phí năng lượng chuẩn hóa tăng 0,14%, carbon chuẩn hóa tăng 0,89% và tổng chi phí gas tăng từ 44,12403 lên 48,75787.

[Bảng tiến độ D2](../r3_gate/progress.md)

## Quyết định D2

**STOP.** Trên đủ tám cặp D2, điểm trung bình `0.05182` giảm 0,40% so với Hybrid P5 (`0.05202`). P90 và ca xấu nhất đạt tiêu chí. Mức giảm trung bình dưới ngưỡng 5%. Trên Minneapolis 4 của `building_0603`, reheat bổ sung kích hoạt ở 426 bước, gồm 278 bước bật thêm HWS.
