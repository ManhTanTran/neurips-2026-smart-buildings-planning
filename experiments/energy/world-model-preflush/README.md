# Tái lập tập cặp preflush qua hồi phục

[Manifest](manifest.json) · [SHA-256](manifest.sha256) · [Phiếu thí nghiệm](../../../docs/experiments/world-model-preflush.md).

## Môi trường và chạy tiếp

Chạy từ thư mục gốc của repo. Dùng Python 3.12.13, starter-kit `1fb75606d12e016463fbc63de704967c5b2bf9d5` và `threadpoolctl==3.6.0`. Starter-kit khóa các bản NumPy, SciPy, pandas, Numba và protobuf. Máy đã chạy dùng Windows 11. Chọn đường dẫn starter-kit khác nếu đã có checkout dùng chung.

```powershell
git -c core.autocrlf=false clone https://github.com/smart-buildings-2026/starter-kit.git starter-kit
git -C starter-kit checkout 1fb75606d12e016463fbc63de704967c5b2bf9d5
uv venv --python 3.12.13 starter-kit/.venv-preflush
$python = 'starter-kit/.venv-preflush/Scripts/python.exe'
uv pip install --python $python -e starter-kit threadpoolctl==3.6.0
$trace = 'experiments/energy/world-model-preflush/traces-v2'
& $python -X utf8 -u -m research.energy.world_model_preflush.run --starter starter-kit --output $trace
& $python -X utf8 -m research.energy.world_model_preflush.analyze --traces $trace
```

`--case p01` chọn một ID đã khóa. Có thể lặp `--case`. Khi gián đoạn, gọi lại cùng `--output` và runner kiểm SHA-256 của các nhánh hoàn tất trước khi dùng lại. Mỗi nhánh chốt tệp NPZ và sidecar theo thứ tự, nên gián đoạn trước khi sidecar xuất hiện sẽ chạy lại nhánh đó. Dùng thư mục đầu ra mới khi đổi môi trường hoặc tái lập độc lập. Chạy một runner tại một thời điểm. `--partial --output <thư-mục-khác>` chấm tạm các cặp đã hoàn tất.

Runner hạ ưu tiên CPU, khóa luồng tính toán số về một và kiểm RAM khả dụng trước mỗi nhánh. Manifest v2 dự trù 8 GiB đĩa cho NPZ. Ước tính v1 thấp vì mỗi nhánh lưu toàn bộ nút khối nhiệt. Mã thu nén ZIP mức 1 và cấp phát lưới khối nhiệt một lần. Mã chấm đọc khối nhiệt theo lô 8 MiB mỗi nhánh để giới hạn RAM. Chỉ kiểm checksum byte giữa lần chạy lại trong cùng môi trường. Khác hệ điều hành hoặc bản dựng thư viện số có thể cho sai số dấu phẩy động.

## Cách ghép và tính kết quả

Một cặp là một tòa và buổi sáng. Tòa 1, 4, 7, 8 thuộc train. Tòa 2, 5 thuộc validation. Tất cả đều là tòa trong tập public train của BTC. Cấu hình tạm chỉ đổi giờ bắt đầu trong cửa sổ 30 ngày; cấu hình gốc, thời tiết, cấu trúc tòa và seed giữ theo manifest. Mỗi nhánh khởi tạo lại simulator và policy, đặt seed người 72101 trước quan sát đầu tiên và chạy lại tiền tố từ 02:00 ngày trước. Lịch giờ tính theo đồng hồ simulator.

Trong cửa sổ 02:30–06:00, nhánh OFF vô hiệu hóa kế hoạch gió preflush và vẫn cập nhật OAT. Trên cùng chuỗi quan sát, runner tìm thời điểm đầu tiên mà đề xuất có kế hoạch preflush và đổi lệnh thật. Tầng v6 chỉ xét quy tắc đã nộp. Tầng sát ngưỡng xét mức nới 0,5 K cho cổng ấm, đặt nhãn v6 nếu lệnh v6 đã đổi ở cùng bước. Nhánh ON phát lại lịch sử tới thời điểm đó, bật theo đề xuất và từ 06:00 dùng nguyên v6. Các chốt gió ngoài, giới hạn phòng lạnh, lịch người và điều khiển còn lại vẫn dùng mã của v6. Khi ON bắt đầu dưới ngưỡng v6 mà nhánh OFF cho thấy v6 sẽ bắt đầu muộn hơn, thu thêm nhánh v6 vòng kín để đo đúng mốc.

Giờ 19:00 ngày làm việc kết thúc ca mục tiêu. Từ 06:00 ngày sau, mốc hồi phục hợp lệ đầu tiên cần 12 bước liên tục có chênh tối đa giữa các nhánh trong bồn ≤0,10 K, giữa các nhiệt độ bình quân phòng ≤0,10 K, và ở từng nút khối nhiệt ≤0,15 K. Hạn là 19:00 ngày sau. Ghi chênh nhiệt ở mốc kết thúc và tổng nhiệt của bồn, phòng/vỏ và khối nhiệt so với mốc nhiệt độ 0 °C. Phân tích chính dùng điểm âm reward chính thức cộng từ quyết định tới hồi phục. Phân tích tại hạn bao gồm cả cặp còn chênh nhiệt. Ngưỡng gần hòa là |ON − OFF| ≤0,005 trên tổng điểm cửa sổ. Không tính bước 5 phút hoặc lượt chạy lại thành buổi mới.

## Schema theo nhánh

Mỗi ID có `off.npz`, `on.npz` và `v6.npz` khi cần. Mở bằng `numpy.load(..., allow_pickle=False)`. Tệp JSON cùng tên ghi thứ tự cột, tham số thực thi, checksum và mã băm trạng thái lúc reset. `decision.json` ghi đặc trưng và lệnh đã chọn trước khi chạy ON. `pair.json` ghi nhánh mốc v6, số bước đổi lệnh, SHA-256 tiền tố và toàn bộ SHA-256 trace. Bảng `trace-index.json` trên GitHub ghi hash và đường dẫn suy ra từ ID + tên nhánh.

| Mảng | Hình dạng và ý nghĩa |
|---|---|
| `timestamp_s`, `observation` | 781 mốc và quan sát công khai trước lệnh, gồm quan sát cuối cùng. Thời gian được mã hóa giây Unix từ đồng hồ mô phỏng. `obs_fields` trong sidecar ánh xạ vị trí cột. |
| `continuous`, `discrete` | 780 lệnh đã được simulator chấp nhận, theo action spec. `action_fields` trong sidecar là thứ tự hợp nhất. Cột rời rạc là các tên chứa `run_command`. Các tên còn lại theo thứ tự của mảng liên tục. |
| `in_shift`, `preflush_ahu` | Cờ lịch làm việc tại thời điểm chọn lệnh và AHU thực thi kế hoạch preflush. Tên AHU theo `ahus`. |
| `zone_occupancy`, `zone_air_k` | Số người bình quân và nhiệt độ phòng trong reward của bước, theo `zones`. Hai nhánh được kiểm khớp số người từng phòng, từng bước. |
| `mass_k`, `tank_k` | Nhiệt độ nút khối nhiệt và nước bồn sau bước. Thứ tự nút là thứ tự lưới solver ở các nút khối nhiệt có ghép dẫn. |
| `envelope_kwh`, `mass_kwh` | Nhiệt lưu trong các ô solver và nút khối nhiệt nội thất, tính theo nhiệt dung trên mốc 273,15 K. Nhiệt lượng bồn tính từ `tank_j_per_k` và `tank_k`. |
| `fan_w`, `cooling_w`, `pump_w`, `gas_w`, `carbon_kg` | Điện quạt, lạnh cơ khí, bơm, công suất gas và kg phát thải carbon của bước. Tích phân W bằng 300 giây để ra kWh. |
| `comfort`, `energy`, `carbon_score`, `score` | Các điểm thành phần có trọng số và tổng điểm theo cách chấm của simulator. Điểm thấp hơn là tốt hơn. |
| `occupied_degree_people_k`, `occupied_cold_degree_people_k`, `occupied_hot_degree_people_k` | Tổng độ lệch ngoài dải tiện nghi có trọng số số người theo phòng. Nhân 1/12 giờ khi cộng thành K·người·giờ. |
| `oat_k` | Nhiệt độ ngoài trời từ cảm biến công khai tại thời điểm ra lệnh. |

Đặc trưng cho quy tắc gồm các cột ở `decision.features`, chỉ lấy từ quan sát và bộ nhớ policy đã có lúc ra quyết định. Lịch người từng phòng, nhiệt trong simulator và mọi quan sát sau quyết định dùng để chấm hoặc kiểm tra ghép cặp. Nếu dùng trace cho world model, chia theo tòa ở manifest trước khi tạo cửa sổ đầu vào. Chỉ đọc đến mốc quyết định khi tạo đặc trưng cho bộ chọn bật/tắt.

## Sàng lọc bổ sung sát cổng ấm

Đợt chính giữ các buổi đã khóa, gồm cả buổi ưu tiên sát ngưỡng mà v6 thực tế muốn bật. Đợt bổ sung khóa bảy buổi bằng thời tiết đến 02:00, chạy chung tiền tố và chỉ giữ buổi đầu mỗi tòa có biên thiếu ấm trong (0; 0,5] K, lệnh đề xuất đổi thật và v6 chưa đổi lệnh. Chốt danh sách trước khi chạy ON/OFF riêng, tối đa bốn tòa. Chạy sau đợt chính để giữ một lượt simulator tại một thời điểm. [Manifest bổ sung](near-manifest.json)

```powershell
$near = 'experiments/energy/world-model-preflush/traces-near'
& $python -X utf8 -u -m research.energy.world_model_preflush.near --starter starter-kit --output $near
# Nếu screening.json có ca được chọn, chấm từ dấu vết khóa sàng lọc.
& $python -X utf8 -m research.energy.world_model_preflush.analyze --traces $near --manifest experiments/energy/world-model-preflush/near-manifest.json --screening "$near/screening.json" --output "$near/analysis"
```

`screening.json` ghi cả buổi v6 bật trước và buổi chưa có đề xuất đổi lệnh. Đây là lượt phát lại tiền tố, nên chỉ các ID có hai nhánh đã chốt mới đóng góp nhãn ghép cặp. Đợt bổ sung được mô tả riêng. Quy tắc ngưỡng được chọn và kiểm định theo đợt chính.

## Nối dài p05 sau hạn gốc (phân tích hậu nghiệm)

Trace nguồn không bị thay đổi. Cặp p05 đã được replay từ reset ở môi trường khóa, với cùng seed, trạng thái và policy. Script xác minh từng phần tử trong cả hai trace tới bước 780 trước khi phân tích phần nối dài; chỉ dùng để báo cáo hồi phục p05, không dùng để chọn rule hoặc thay nhãn protocol. Kết quả và hash nằm ở `experiments/energy/world-model-preflush/extension-p05/result.json`; NPZ lớn được giữ cục bộ ở cùng thư mục.

```powershell
& $python -X utf8 -u -m research.energy.world_model_preflush.extend_p05
```
