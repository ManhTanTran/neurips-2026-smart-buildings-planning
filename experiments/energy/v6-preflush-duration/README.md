# Dữ liệu preflush ngắn và đủ trên v6 Rule

[Manifest đã khóa](manifest.json) · [SHA-256 thiết kế](manifest.sha256) · [Phiếu thử nghiệm](../../../docs/experiments/v6-preflush-duration.md) · [Báo cáo](../../../reports/energy/v6_preflush_duration.md).

Đối chứng là v6 Rule Version 2, submission #59612289. Mỗi mẫu là một buổi sáng tại một tòa trong public train của simulator. Seed người là 72101, seed reset và NumPy là 1729. Tòa 1, 4, 7, 8 dùng để thu dữ liệu. Tòa 2 và 5 dành cho xác nhận sau khi khóa rule hoặc mô hình. Hai ca p05 và p10 thuộc thí nghiệm trước và được dành cho chẩn đoán.

## Thiết kế

- Cửa sổ danh định trước giờ mở có 42 bước 5 phút. Trần cho mỗi AHU là ⌊42 × 3/4⌋ = 31 bước. Dùng lịch và cấu hình, với bộ đếm tăng khi AHU tạo kế hoạch preflush v6 và lệnh của bước được chấp nhận. Bước bật đầu được tính. Khoảng nghỉ do chốt không làm tăng hoặc đặt lại số đếm. Đầu buổi kế tiếp bắt đầu lại từ 0.
- Khi một AHU đạt trần trong buổi mục tiêu, gọi lại nhánh dispatch CMA của v6. Các chốt thời tiết, phòng lạnh, lịch người và logic của các hệ khác tiếp tục hoạt động. Từ 06:00, cả hai nhánh chạy nguyên v6 trên trạng thái của nhánh đó.
- Trước vòng kín, kiểm từng byte lệnh của notebook trên quan sát lưu trữ. Phát lại simulator từ reset đến 06:00 để kiểm quan sát và điện quạt. Tại mỗi bước có khả năng cắt, so hai lệnh từ cùng quan sát và bộ nhớ của v6. Gate yêu cầu đổi lệnh RUN 1→0 trong khi RUN v6 đã được áp dụng, lưu lượng v6 > 10⁻⁶ m³/s và quạt v6 > 1 W, trên ít nhất hai tòa train.
- Mỗi nhánh vòng kín bắt đầu lúc 02:00 ngày trước. Điểm và các đại lượng được cộng trên nửa khoảng từ lệnh kích hoạt đầu của v6 đến thời điểm sau bước hồi phục cuối. Từ 06:00 ngày sau, tìm mốc có 12 bước liên tiếp mà chênh bồn ≤ 0,10 K, chênh lớn nhất giữa các phòng tương ứng ≤ 0,10 K, và chênh lớn nhất tại các nút khối nhiệt tương ứng ≤ 0,15 K. Hạn chung là 19:00 cùng ngày. Chi phí hồi phục được tính từ 19:00 buổi thử đến mốc chung.
- Điểm thấp hơn có lợi. Nhãn là tổng điểm ngắn trừ đủ. Nhãn chính để trống ở cả ca kiểm duyệt và ca không đổi lệnh. Cột đến hạn luôn dùng cửa sổ chung. Gần hòa nếu |Δ| ≤ 0,005. Vi phạm tiện nghi nếu mức tăng phạt tiện nghi có trọng số trung bình mỗi bước có người > 10⁻⁷. Từng cặp dùng cùng lịch người từng phòng và thời tiết.

## Tệp bàn giao

| Tệp | Nội dung |
|---|---|
| [audit-status.json](audit-status.json) | Trạng thái gate, tòa đạt, môi trường và bằng chứng lỗi nếu có. |
| [audit-mornings.csv](audit-mornings.csv), [audit-buildings.csv](audit-buildings.csv), [audit-ahu.csv](audit-ahu.csv), [audit-events.csv](audit-events.csv) | Thống kê theo buổi, tòa, buổi/AHU và bước/AHU. Bảng theo tòa dùng các ca đủ điều kiện vào gate. Điện phần đuôi là điện đo trên v6 sau khi AHU đã dùng hết 31 lượt. Cột điện tại lệnh cắt vẫn thuộc quỹ đạo v6. |
| [pairs.csv](pairs.csv), [pairs.json](pairs.json) | Một dòng mỗi buổi train. Các cột feature lấy tại lần bật đầu. JSON giữ trạng thái, điểm mỗi nhánh, từng đoạn, chứng cứ kiểm tiền tố và checksum trace. |
| [pairs-ahu.csv](pairs-ahu.csv) | Một dòng mỗi AHU/buổi, ghi số bước mỗi nhánh, số lệnh RUN khác nhau và chênh điện quạt trước 06:00. |
| [trace-index.json](trace-index.json), [artifacts.sha256](artifacts.sha256) | Tên và SHA-256 của trace gọn công bố và trace đầy đủ lưu cục bộ. Index ghi thứ tự action, quan sát, AHU, phòng và provenance từng nhánh. |

Mở trace gọn bằng `numpy.load(path, allow_pickle=False)`. Tệp gọn giữ mọi lệnh và đầu ra đo theo bước. Tệp đầy đủ giữ thêm quan sát công khai từng bước và lưới nhiệt khối. Cả hai dạng dùng thứ tự cột trong sidecar. `timestamp_s` mã hóa đồng hồ simulator theo epoch để so sánh bước. `continuous` và `discrete` là action simulator chấp nhận. `ahu_run`, `ahu_flow_m3s`, `ahu_fan_w` và `preflush_ahu` theo thứ tự AHU. Điện tích phân từ W bằng 300/3.600.000 kWh mỗi bước. `carbon_kg` là số kg phát thải mỗi bước. `score` là âm reward chính thức. `zone_occupancy`, `zone_air_k` và `tank_k` dùng để xác nhận cặp hoặc chấm điểm. Cột `feature_*` trong CSV dùng quan sát và bộ nhớ policy đã có lúc ra quyết định.

## Tái lập trên Windows

Dùng Python 3.12.13. Các bản thư viện khi chạy được ghi trong provenance. `--source` cần thư mục trace v2 đã xác minh của [thí nghiệm bật/tắt](../world-model-preflush/README.md). Bộ manifest cũ dùng checksum byte của các tệp public train ở dạng CRLF khi chạy trên Windows. Giữ tùy chọn checkout sau để tái lập đúng các checksum đó.

```powershell
git clone --config core.autocrlf=true https://github.com/smart-buildings-2026/starter-kit.git starter-kit
git -C starter-kit checkout --detach 1fb75606d12e016463fbc63de704967c5b2bf9d5
uv venv --python 3.12.13 starter-kit/.venv-preflush
$python = 'starter-kit/.venv-preflush/Scripts/python.exe'
uv pip install --python $python -e starter-kit threadpoolctl==3.6.0
$local = 'experiments/energy/v6-preflush-duration/local'
$source = 'experiments/energy/world-model-preflush/traces-v2'
# Nếu cần tạo lại trace v2, chỉ chạy tám ca train dùng cho audit.
$auditCases = @('--case', 'p01', '--case', 'p03', '--case', 'p12', '--case', 'p06',
                '--case', 'p09', '--case', 'p07', '--case', 'p11', '--case', 'p05')
& $python -X utf8 -u -m research.energy.world_model_preflush.run --starter starter-kit --output $source @auditCases
& $python -X utf8 -u -m research.energy.v6_preflush_duration audit --starter starter-kit --source $source --output $local
& $python -X utf8 -u -m research.energy.v6_preflush_duration pairs --starter starter-kit --output $local
& $python -X utf8 -m research.energy.export_v6_preflush_duration --local $local --output "$local/export"
```

Có thể lặp `--case` để chạy tiếp ca đã khóa. Runner chỉ dùng lại nhánh nếu checksum và provenance còn khớp. Một thư mục đầu ra giữ audit lẫn các cặp. Nên đối chiếu các hash trong `artifacts.sha256` trước khi đưa bảng cho Chat 2. Khi tái lập ở nền tảng khác, so kết quả số và parity trong cùng môi trường chạy. File sidecar ghi thời gian chạy, vì vậy bản tạo lại có thể có SHA-256 khác dù trace trùng.
