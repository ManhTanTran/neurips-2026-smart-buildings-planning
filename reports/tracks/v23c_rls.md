# v23c_rls · Nhận dạng nhiệt trực tuyến theo zone

**Dừng cấu hình RLS đã chạy, giữ v23c làm đối chứng.** [Kaggle CPU](https://www.kaggle.com/code/tantranmanh/v23c-rls-cpu) đã hoàn tất `confirm` ngày 14/12/2026. Điểm train gần như hòa, dự báo một bước kém hơn và chi phí tính tăng. Không có bằng chứng RLS cải thiện điểm. Chưa chạy dev_14, không suy ra điểm public.

## Kết quả Kaggle

Đã kiểm tra CRC ZIP, 40 checksum biên nhận, mã nguồn, tám tham số, khóa sàng, danh sách ca và 2.016 bước/lượt. Đủ 20 cặp khớp seed, SHA ban đầu và SHA người. Tính lại MAE, điểm ghép cặp và bootstrap từ các biên nhận khớp JSON tổng hợp. Sai lệch lớn nhất khi kiểm tra độ trễ trên 12 bước đầu mỗi lượt là 0,0000153 K. ZIP không chứa chuỗi reward từng bước nên không thể tái tính từ reward thô.

| Chỉ số train | v23c | RLS | Δ |
|---|---:|---:|---:|
| Điểm đều | 0,014564224333 | 0,014564355211 | +1,309 × 10⁻⁷ |
| Năng lượng | 0,006249348723 | 0,006249457502 | +1,088 × 10⁻⁷ |
| Carbon | 0,007904395271 | 0,007904419315 | +2,404 × 10⁻⁸ |
| Tiện nghi | 0,000410480345 | 0,000410478399 | −1,947 × 10⁻⁹ |
| 06–10h | 0,005242323782 | 0,005242419466 | +9,568 × 10⁻⁸ |
| Ngoài 06–10h | 0,009321900552 | 0,009321935745 | +3,519 × 10⁻⁸ |
| Policy, ms/bước | 3,121 | 4,398 | +40,91% |
| Vòng lặp, ms/bước | 195,726 | 201,138 | +2,76% |

- Sàng bốn ca cho Δ −0,000112%, thắng 2/4. Trên 468 mẫu đủ điều kiện, MAE một bước là 0,01382 K so với 0,00576 K của observer. Vòng kín vẫn chạy để kiểm chứng cấu hình đã định.
- Train có Δ +0,000899%, khoảng bootstrap ghép 95% từ −0,000117% đến +0,003495%. Thắng 5, hòa 8, thua 7 lượt. Theo trung bình hai seed, thắng 2/10 tòa là Atlanta 1012 và Singapore 1011. Bỏ tòa tốt nhất 1011 thì Δ +1,509 × 10⁻⁷. Xấu nhất là 1017/phoenix_4 seed 73002 với Δ +2,739 × 10⁻⁶. Bỏ cả tòa 1017 thì Δ −6,864 × 10⁻⁹, cho thấy dấu trung bình phụ thuộc một tòa.
- 06–10h đóng góp 35,99% tổng chi phí v23c. Cả khung này và phần còn lại đều tăng nhẹ. Chưa có căn cứ quy phần chi phí buổi sáng cho sai số observer.
- Tính theo tỷ trọng mùa đông 40% trên nền v23c, điểm tăng từ 0,014564224333 lên 0,014564455902 (+0,001590%). Ba lượt vượt tiêu chí tiện nghi T6 gồm cả hai seed 1010 và seed 73001 của 1005. Điểm sau phạt 0,016499615625.

### MAE trên trace v23c, đơn vị K

| Nhóm | Observer 1 | RLS 1 | Giữ nhiệt 1 | Observer 6 | RLS 6 | Giữ nhiệt 6 |
|---|---:|---:|---:|---:|---:|---:|
| Toàn bộ | 0,00508 | 0,10854 | 0,02500 | 0,08692 | 0,61722 | 0,14388 |
| 06–10h | 0,00704 | 0,13358 | 0,01582 | 0,08949 | 0,72865 | 0,07703 |
| Khởi động | 0,03303 | 0,32992 | 0,22595 | 0,66747 | 1,80422 | 1,11203 |
| Có người | 0,00432 | 0,13270 | 0,00804 | 0,08240 | 0,74893 | 0,06233 |
| Đủ điều kiện trộn | 0,01292 | 0,02287 | 0,05480 | 0,32325 | 0,30053 | 0,44362 |

RLS chỉ tốt hơn observer ở chân trời sáu bước trên 2.023 mẫu đủ điều kiện, trong khi lệnh sử dụng dự báo một bước. Ở vòng kín, RLS cập nhật 1.675.671 lần nhưng chỉ trộn 2.016/533.044 lượt zone cần lạnh (0,378%). Có 12/20 lượt thay đổi SHA hành động. Cơ chế có hoạt động, song bộ lọc độ tin cậy không chọn được tập có lợi thế một bước tính chung. Không nên tăng tỷ lệ trộn dựa trên kết quả này.

### Phiên bản và dữ liệu lưu

Bản đã gửi chạy `confirm` với Agg và stdout không đệm, SHA-256 nguồn nhúng `39497781188c5a831204d9cc630141d34cde64bc6354d4faddb991d0a9c36850`. Notebook ở commit 83bf5d2 mặc định `smoke`, nguồn `f3789bca524e4cf3b3719f1df9305117dab9a48713b7a45d555b3d0721d1e2ec`. Đã giải nén và so từng tệp. Bản cuối thêm tổng hợp nền sàng, bỏ đồng hồ phụ, lọc đặc trưng không hữu hạn khi xét trộn và cách ly thêm bước sau nhảy nhiệt ≥ 3 K. Mỗi nhánh có 86 mẫu bị loại, toàn bộ ở 8 lượt mùa đông có 0 lần trộn và SHA hành động trùng đối chứng. Không thể khẳng định bản cuối sẽ có hành động y hệt trên các lượt đó. Các số liệu trên chỉ thuộc bản đã gửi. Không dùng ZIP này để resume với bản cuối.

[JSON tổng hợp](v23c_rls_kaggle.json) và [CSV từng lượt](v23c_rls_kaggle.csv) lưu cùng báo cáo. ZIP gốc ở `experiments/energy/v23c_rls/v23c_rls.zip` trong worktree, SHA-256 `306e99c156ab1d0acf143b35a78c0e24ab85121b9269caae984bc4b12e12de12`.

## Đối chứng

Nhánh `research/v23c_rls` xuất phát từ `666e739`. [T6](t6.md) và [biên nhận tổng hợp](t6.json) xác nhận g01-02 trên v20, public 0,00936 và điểm train lịch sử có trọng số 0,0145785855 với 4/20 lượt vi phạm tiêu chí tiện nghi. Không có tệp ứng viên g01-02 chứa từng giá trị trong checkout này. Tám số trong [policy.py](../../research/energy/v23c_rls/policy.py) lấy từ đặc tả task C. Giống `run_t6_train.py` và `tune_v16.run_one`, lớp con của V20 nhận đủ tám thuộc tính lớp trước khởi tạo. Mỗi lượt in và assert tám giá trị trên instance. SHA-256 manifest khớp `826585a092ba65251d9dad412ba5a4b4c7b4ea8ce773d60e5b57a9cece487c2e`.

Thứ tự phân giải thực tế đi từ V20 qua V6, PreflushControl, RulePreflush, V3, CmaConstants, V2, ModularHbdPolicy rồi các mixin V1. V1 cập nhật observer và gọi lịch. V2 bổ sung chốt áp suất, V6 có thể chọn gió ngoài trước dispatch V2. Experiment gọi xong toàn bộ chuỗi `_targets` mới chuẩn bị hiệu chỉnh. Trong `_dispatch`, chỉ điều chỉnh nhiệt độ các zone có nhiệt thả nổi vượt biên trên, AHU đang được phép chạy, không preflush và không zone nào cần sưởi. Giữ nguyên biên, tải, quán tính, lịch và bộ tối ưu gốc. Không chỉnh ước lượng trong bộ nhớ observer. Khi `enabled=False`, notebook đối chiếu từng byte lệnh song song với v23c chuẩn và ngừng nếu có lệnh dự phòng.

## Thời gian và chống rò rỉ

[Phụ lục B.11](https://arxiv.org/html/2611.33656v1) gợi ý kiểm tra độ trễ, giới hạn hiệp phương sai và bỏ bước nhảy lớn. Đã đọc riêng [environment.py](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/environment/environment.py), [simulator_building.py](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/simulator_building.py) và [SimulatorFlexibleGeometries](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/simulator_flexible_floor_plan.py#L266-L475). Sau nhận lệnh, `wait_time` gọi `execute_step_sim`. VAV lưu nhiệt trung bình theo diện tích trước khi giải trường nhiệt. Quan sát trả về sau bước này vẫn đọc cảm biến trước bước giải.

Vì vậy y[k−1] → y[k] dùng u[k−2]. Tại k, y[k] và u[k−1] dự báo y[k+1]. Mẫu dự báo được lưu trước khi biết đích, chấm rồi mới cập nhật RLS khi đích đến. Mẫu đầu phát tại k=1. Test xung giả xác minh ghép lệnh. Trên Kaggle, 12 bước đầu mỗi lượt so tập nhiệt VAV đã sắp xếp với nhiệt trước bước giải ở phía evaluator, dừng nếu sai lệch ≥ 0,001 K. Phép so này kiểm tra độ trễ chung, không kiểm tra hoán vị zone. Reward, trạng thái thật và dữ liệu người nội bộ chỉ dùng ở phía chấm điểm.

## Cấu hình duy nhất

- Học ΔT với ba biến gồm 1, (T ngoài − T phòng)/20 và gain0 × [coil + G × (T cấp − T phòng)] từ lệnh đã lưu. Chặn đặc trưng trong ±4. Hệ số ban đầu (0, 0,04, 0,4), cận dưới (−0,5, 0, 0), cận trên (0,5, 0,8, 1,5). Hệ số quên 0,995, P ban đầu I/3, đối xứng hóa, giới hạn trace 1, kiểm tra trị riêng và reset riêng zone lỗi.
- Bỏ mẫu thiếu, |ΔT| ≥ 3 K và bước không có thay đổi ngoại lực chuẩn hóa vượt 0,002. Khoanh cả hai chuyển tiếp quanh mẫu nhảy. Reset toàn bộ theo episode.
- Chỉ trộn khi đã có trên 24 cập nhật và MAE làm trơn của RLS thấp hơn observer trên mẫu học của zone. Tỷ lệ tối đa 35%, hiệu chỉnh tối đa 0,2 K. Dùng hiệu dự báo cùng chân trời một bước để tránh bù trễ hai lần. Dấu lợi thế ở tập con đủ điều kiện được báo riêng, vòng kín dùng kiểm định cấu hình này ngay cả khi lợi thế chung chưa rõ.
- Với sáu bước, giữ tín hiệu HVAC của lệnh gần nhất, nhiệt ngoài, chế độ và tải tại gốc, cập nhật khối nhiệt chậm của observer theo dự báo. Persistence giữ y[k]. MAE tính trên cùng mẫu hữu hạn của cả ba, gộp theo số quan sát zone. Nhãn tại gốc dự báo gồm toàn bộ, 06–10h, khởi động trước giờ tiện nghi, có người và đủ điều kiện trộn. Các nhóm có thể giao nhau. Mốc giờ 06–10 chỉ dùng phân tích.

## Chạy và đọc kết quả

1. Mở [notebook](../../notebooks/v23c_rls.ipynb) trên Kaggle CPU, bật Internet. Mã và manifest nhúng sẵn. Cần curl, pip/uv, quyền tải starter-kit commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`, Python 3.12 và gói theo `uv sync --frozen --no-dev`. Dùng `STAGE="smoke"` để thử 96 bước mỗi nhánh. Không gộp smoke vào train.
2. Đổi sang `screen` rồi `confirm`. Chạy lại cell cấu hình và cell cuối. Sàng trên 1010/phoenix_3, 1011/singapore_3, 1012/atlanta_3, 1015/minneapolis_2, seed 73001. Chạy toàn bộ nền trước, đo MAE và đóng góp 06–10h rồi đánh giá ứng viên. Khóa SHA mã, tham số và kết quả sàng. Train đủ 10 ca T6 gồm 1014/fairbanks_1 × 73001, 73002 × 2.016 bước mỗi lượt. Tái sử dụng bốn cặp sàng với `selection=true`. Đây là train có dùng lại dữ liệu chọn.
3. `LIMIT` giới hạn số lượt mới. Lưu sau từng lượt đủ bước. Nếu đổi phiên, gắn ZIP trước đó làm Kaggle Input và đặt `RESUME` tới tệp ZIP. Lượt bị ngắt chạy lại từ đầu. Chỉ khôi phục khi SHA mã, mô tả lượt và checksum khớp. Không sửa mã giữa các lô.
4. Khi có ngân sách, chọn `dev_14`, đặt `DEV` trỏ tới thư mục chứa `splits-v2.yaml` và `scenarios/<building>/<weather>/{config.gin,config.yaml,floor_plan.npy,zone_map.npy}`. Dùng split đúng SHA, D2 và sáu cặp D3/D4 đã chọn, seed 71004, 8.640 bước. Kiểm tra SHA nội dung khi resume. Cần dữ liệu dev bên ngoài, chưa kiểm chứng nguồn các tệp scenario dev trong phiên này.
5. Tải `/kaggle/working/v23c_rls.zip`. CSV có một dòng mỗi lượt, JSON riêng từng lượt, log JSONL, lock và tổng hợp JSON. Khi không có can thiệp, kiểm tra `updates`, `flat`, `invalid`, `cooling`, `eligible_1.n`, `blended` và `changed_runs` trước khi thử thay đổi cấu hình.

Mỗi lượt lấy abs(mean(reward)), trung bình đều theo lượt. Ghép theo case, seed, steps, initial_sha, occupancy_sha. Δ = RLS − v23c, % chia cho v23c. Tách comfort, energy, carbon theo đúng thành phần −reward. `morning` và `rest` chia tổng số bước để tính cả chi phí trả lại. Báo số lượt và số tòa thắng, lượt xấu nhất, Δ sau bỏ tòa tốt nhất và khoảng bootstrap 95% từ 5.000 lần lấy mẫu lại theo tòa khi có ít nhất bốn tòa. Khoảng trên sàng chỉ mô tả mẫu nhỏ. `policy_ms` đo get_action, `step_ms` đo vòng lặp trừ thời gian chạy policy phụ. Chi phí chẩn đoán phía chấm vẫn nằm trong thời gian vòng lặp.

`T6_rebased_v23c` tính riêng trọng số để mùa đông chiếm 40% điểm nền v23c và báo phạt tiện nghi T6. Báo cáo lịch sử dùng trọng số theo v20 khi chạy CMA. Thiếu biên nhận v20 từng ca để phục dựng đúng các trọng số lịch sử, nên không so trực tiếp hai số.

Chỉ cân nhắc giữ nếu điểm toàn lượt giảm, lợi ích bền sau bỏ tòa tốt nhất, rủi ro tiện nghi và chi phí tính toán chấp nhận được. Nếu MAE cải thiện nhưng điểm tăng, kiểm tra đường trộn và nhóm tòa xấu. Nếu không có lợi ích ổn định, dừng hoặc giữ trạng thái chưa kết luận.

## Xác minh local

Từ thư mục gốc worktree, dùng Python với NumPy, SciPy, PyYAML, pytest và nbformat.

```powershell
python -X utf8 -m pytest research/energy/v23c_rls/test_v23c_rls.py -q
python -X utf8 research/energy/v23c_rls/build.py
```

Đã qua 8 test dữ liệu giả, gồm parity, đổi 1/4/31 zone, reset, mất cảm biến, chuỗi hằng, P suy biến, xung trễ, nhánh làm mát, chuẩn hóa chấm điểm, ghép sai SHA và resume. Đã kiểm tra schema và biên dịch mọi cell. Trên Windows đã cài sạch Python 3.12.13 với 59 gói theo lockfile, dùng mã bung từ notebook, đổi đường dẫn tạm và dùng starter-kit đã tải đúng commit để chạy các cell thiết lập và preflight. Đã kiểm tra nguồn thời tiết cả LF và CRLF. Không chạy mô phỏng local. Kết quả Linux Kaggle thuộc phiên bản đã ghi ở trên.
