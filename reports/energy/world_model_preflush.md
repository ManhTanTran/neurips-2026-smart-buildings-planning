# Kết quả thí nghiệm cặp preflush qua hồi phục

Ngày 10/12/2026. Mốc: v6 Rule Kaggle submission #59612289, điểm 0,00941. Phiếu, protocol, manifest và mã tái lập: [phiếu thu](../../docs/experiments/world-model-preflush.md), [manifest](../../experiments/energy/world-model-preflush/manifest.json), [README](../../experiments/energy/world-model-preflush/README.md).

## Tính hợp lệ và mẫu số

Chấm lại trace v2 bằng `research.energy.world_model_preflush.analyze`. Manifest SHA-256 `24764a5d325367c449a024386eca3d0aef78620ed8c8954803051c165ff6fd9d`; starter-kit `1fb75606d12e016463fbc63de704967c5b2bf9d5`; v6 notebook SHA `e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b`. Analyzer kiểm hash trace trong sidecar, tiền tố đến thời điểm rẽ nhánh, trạng thái khởi đầu, thời tiết/lịch người, và lệnh preflush đổi thật. 9 cặp đã có đều đổi lệnh; không cặp lặp hay không đổi lệnh. Đây là xác minh trace đã lưu, không phải chạy lại simulator.

Trace hiện có p01–p09; p10–p12 chưa hoàn tất. Mẫu số: 9/12 cặp thu được, 9/9 đổi lệnh, 7/9 hồi phục chung, 2/9 chưa hồi phục tại hạn. Phân tích chính: 7 cặp hồi phục, gồm 5 train trên 3 tòa (4,7,8), 2 validation nhưng chỉ trên tòa 2. Cặp chưa hồi phục: p04 (validation, tòa 5) và p05 (train, tòa 1). Không gộp các bước 5 phút thành mẫu độc lập.

## Bảng kết quả từng cặp

Điểm tích lũy từ quyết định tới hồi phục chung; thấp hơn tốt hơn. Δ là ON−OFF (âm nghĩa ON tốt hơn). Với cặp chưa hồi phục, chỉ báo Δ tại hạn 19:00 ngày sau. ON là v6 ở các ca tầng v6; parity và các lệnh đổi được ghi trong chỉ mục trace. `v6−min(ON,OFF)` là lợi ích oracle tối đa.

| ID | Tòa / tập | Khí hậu | Bước đổi | Hồi phục | Δ ON−OFF | ON / OFF / v6 | Oracle v6−min | Δ tại hạn |
|---|---|---|---:|---|---:|---|---:|---:|
| p01 | 8 / train | Denver | 38 | Có | −0,115423 | 1,741541 / 1,856964 / 1,741541 | 0 | — |
| p02 | 2 / validation | Atlanta | 42 | Có | −0,070927 | 1,515732 / 1,586659 / 1,515732 | 0 | — |
| p03 | 7 / train | Phoenix | 33 | Có | −0,042796 | 1,853227 / 1,896023 / 1,853227 | 0 | — |
| p04 | 5 / validation | Fairbanks | 42 | Không | — | 1,841484 / 1,968513 / 1,841484 tại hạn | — | −0,127029 |
| p05 | 1 / train | Atlanta | 37 | Không | — | 0,404936 / 0,388376 / 0,404936 tại hạn | — | +0,016560 |
| p06 | 4 / train | Phoenix | 42 | Có | −0,032700 | 1,853227 / 1,885928 / 1,853227 | 0 | — |
| p07 | 8 / train | Denver | 25 | Có | −0,033548 | 2,769329 / 2,802877 / 2,769329 | 0 | — |
| p08 | 2 / validation | Atlanta | 42 | Có | −0,058894 | 2,134517 / 2,193411 / 2,134517 | 0 | — |
| p09 | 7 / train | Phoenix | 37 | Có | −0,031446 | 1,925131 / 1,956576 / 1,925131 | 0 | — |

Bảng đầy đủ có thành phần điểm, quạt/lạnh/bơm/gas/carbon, tiện nghi, nhiệt lưu và cờ hồi phục: [`pairs.csv`](../../experiments/energy/world-model-preflush/analysis-preview-v2/pairs.csv). Thống kê và bất định: [`summary.json`](../../experiments/energy/world-model-preflush/analysis-preview-v2/summary.json). Chỉ mục đường dẫn/hash trace: [`trace-index.json`](../../experiments/energy/world-model-preflush/analysis-preview-v2/trace-index.json). NPZ lớn không đưa lên Git; tái tạo theo README và đối chiếu SHA-256 trong index.

## So sánh, rule và mức đủ dữ liệu

Train hồi phục có 5 cặp trên ba tòa. ON là v6, vì vậy lợi ích oracle `v6−min(ON,OFF)` bằng 0 trong 5/5; dữ liệu không cho thấy hoàn cảnh mà tắt preflush tốt hơn sau hồi phục. Trung bình cân bằng theo tòa Δ ON−OFF = −0,048102; bootstrap theo cụm tòa 10.000 lần, seed 20612, CI 95% [−0,074485; −0,032700]. Năm ca train đều có Δ âm; coverage chỉ Denver/Phoenix và tòa 4/7/8. Điểm v6 trung bình trên cửa sổ train hồi phục là 1,218821.

Tiêu chí thực tế khóa trước validation: chỉ chọn rule nếu lợi ích theo tòa train ≥0,005 điểm/buổi (ngưỡng gần hòa đã khóa), CI bootstrap 95% không qua 0, và không vượt gate tiện nghi 1e−7 điểm trên mỗi bước có người; nếu không thì giữ v6. Lưới ngưỡng, phép bootstrap và gate này đã được ghi trong manifest/analyzer trước khi chấm. Không có rule được chọn: các ca train hồi phục không có cả hai dấu lợi/hại để học điều kiện. Analyzer đã đọc thống kê validation dạng mô tả ở lượt `--partial`, nên validation không còn mù; không có rule nào được khóa rồi chấm validation một lần.

Tại hạn 19:00, 8/9 trace đủ thời lượng (p09 kết thúc ở bước 624, trước hạn bước 780). Lợi ích oracle cân bằng theo tòa là 0,00414 điểm ở train (CI 95% [0; 0,01242]) và 0 ở validation; phần train đến hoàn toàn từ p05 đang bị kiểm duyệt, không phải lợi ích sau hồi phục. p04 không có lợi oracle tại hạn. Báo riêng kết quả này, không thay phân tích chính.

Gate pilot world model khóa trước yêu cầu ≥24 cặp đổi lệnh hồi phục (≥12 train, ≥8 validation), ≥3 tòa train, ≥2 validation, ≥4 khí hậu phủ chung, và có ngữ cảnh lợi/hại ở cả hai tập. Hiện chỉ 7/24 hồi phục, 5 train và 2 validation; validation hồi phục chỉ một tòa/Atlanta; khí hậu validation còn thiếu, không có dấu lợi/hại đối nghịch ở primary. **Chưa đủ để pilot world model hoặc quy tắc bật/tắt.** Dừng chọn rule với số liệu hiện tại. Cần hoàn tất p10–p12 và thu thêm ca hồi phục trên nhiều tòa/khí hậu, đặc biệt tòa validation 5, bối cảnh gây hại, và tòa 1. Thử nghiệm nhị phân này không xác định thời lượng preflush tối ưu.

## Tái lập

Trace v2 đã lưu được chấm một phần bằng:

```powershell
$python = 'starter-kit/.venv-preflush/Scripts/python.exe'
& $python -X utf8 -m research.energy.world_model_preflush.analyze --traces experiments/energy/world-model-preflush/traces-v2 --output experiments/energy/world-model-preflush/analysis-final --partial
```

Cần bỏ `--partial` sau khi p10–p12 hoàn tất. Không có lần nộp Kaggle nào được thực hiện.
