# Kết quả cuối: thu cặp preflush qua hồi phục

Cập nhật 10/12/2026. Mốc chính: v6 Rule Kaggle #59612289, điểm 0,00941. [Phiếu thí nghiệm](../../docs/experiments/world-model-preflush.md) · [Manifest v2](../../experiments/energy/world-model-preflush/manifest.json) · [README tái lập](../../experiments/energy/world-model-preflush/README.md).

## Kiểm định trace và mẫu số

Đã hoàn tất 12/12 cặp manifest, mỗi cặp đổi lệnh thật; không cặp lặp và không cặp không đổi lệnh. p10 tái sử dụng OFF đã lưu sau khi kiểm checksum; p11–p12 chạy mới. Analyzer kiểm hash trace/sidecar, trạng thái khởi tạo, tiền tố trước quyết định, quan sát, lệnh, lịch người và thời tiết. Manifest SHA-256 `24764a5d325367c449a024386eca3d0aef78620ed8c8954803051c165ff6fd9d`, starter-kit `1fb75606d12e016463fbc63de704967c5b2bf9d5`, notebook v6 SHA `e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b`. Các tệp lớn được lưu cục bộ tại `experiments/energy/world-model-preflush/traces-v2/`; bảng trace-index công khai checksum và metadata để đối chiếu. Không đưa NPZ nhiều GB lên Git.

Theo giao thức gốc, 9/12 cặp hồi phục trước hạn chung; 3/12 bị kiểm duyệt tại hạn: p04, p05, p11. Không đổi các nhãn này dù p05 được nối dài riêng sau đó. Train có 8 cặp (6 hồi phục trên ba tòa: 4,7,8); validation có 4 cặp (3 hồi phục trên hai tòa: 2,5). Trong ca hồi phục, phân bố thắng ON/OFF là 8 lợi / 1 hại; 0 gần hòa theo biên khóa ±0,005. Khí hậu tổng thể: Denver 2, Atlanta 5, Phoenix 4, Fairbanks 1; khí hậu hồi phục: Denver 2, Atlanta 3, Phoenix 4. Train hồi phục phủ Denver/Atlanta/Phoenix; validation hồi phục phủ Atlanta/Phoenix.

## Bảng từng cặp — giao thức hạn gốc

Điểm thấp hơn tốt hơn. Δ = ON−OFF từ quyết định tới hồi phục chung; ở cặp chưa hồi phục, Δ chỉ là tích lũy đến hạn 19:00 hôm sau. `v6−min` là oracle gain không âm theo kết quả cùng cửa sổ.

| ID | Tòa / tập | Khí hậu | Bước đổi | Hồi phục | Δ ON−OFF | ON / OFF / v6 | v6−min sau hồi phục | v6−min tại hạn |
|---|---|---|---:|---|---:|---|---:|---:|
| p01 | 8 / train | Denver | 38 | Có | −0,115423 | 1,741541 / 1,856964 / 1,741541 | 0 | 0 |
| p02 | 2 / val | Atlanta | 42 | Có | −0,070927 | 1,515732 / 1,586659 / 1,515732 | 0 | 0 |
| p03 | 7 / train | Phoenix | 33 | Có | −0,042796 | 1,853227 / 1,896024 / 1,853227 | 0 | 0 |
| p04 | 5 / val | Fairbanks | 42 | Không | −0,127029 | 1,841484 / 1,968513 / 1,841484 tại hạn | — | 0 |
| p05 | 1 / train | Atlanta | 37 | Không | +0,016560 | 0,404936 / 0,388376 / 0,404936 tại hạn | — | 0,016560 |
| p06 | 4 / train | Phoenix | 42 | Có | −0,032700 | 0,596731 / 0,629432 / 0,596731 | 0 | 0 |
| p07 | 8 / train | Denver | 25 | Có | −0,033548 | 1,100412 / 1,133960 / 1,100412 | 0 | 0 |
| p08 | 2 / val | Atlanta | 42 | Có | −0,058894 | 1,362216 / 1,421109 / 1,362216 | 0 | 0 |
| p09 | 7 / train | Phoenix | 37 | Có | −0,031446 | 1,424282 / 1,455728 / 1,424282 | 0 | 0 |
| p10 | 5 / val | Phoenix | 40 | Có | +0,023607 | 0,294085 / 0,270478 / 0,294085 | 0,023607 | 0,058770 |
| p11 | 1 / train | Atlanta | 40 | Không | −0,109083 | 1,757146 / 1,866229 / 1,757146 tại hạn | — | 0 |
| p12 | 4 / train | Atlanta | 42 | Có | −0,071286 | 2,201048 / 2,272334 / 2,201048 | 0 | 0 |

### Tổng hợp v6 và oracle gain

Phân tích chính dùng cặp đã hồi phục. Trung bình Δ ON−OFF cân bằng theo tòa là −0,040980 điểm; bootstrap cụm tòa 95% [−0,066157; −0,008157]. Train: −0,054533 [−0,074485; −0,037121], 6 ca/3 tòa. Validation: −0,020651 [−0,064910; +0,023607], 3 ca/2 tòa. Độ bất định validation còn lớn và chỉ có hai tòa.

`v6−min(ON,OFF)` sau hồi phục chỉ khác 0 ở p10: **0,023607**, validation, tòa 5, Phoenix. Bởi vậy toàn bộ dư địa oracle sau hồi phục quan sát được đến từ validation này; train có 0, 6 ca/3 tòa. Đây là lợi ích tối đa biết trước kết quả, không phải lợi ích của một rule đã học.

Tại hạn gốc, 12/12 cặp có trace đến hạn. Δ ON−OFF có 10 lợi, 2 hại và 0 gần hòa theo biên khóa. `v6−min` khác 0 ở p05 (0,016560; train, tòa 1, Atlanta) và p10 (0,058770; validation, tòa 5, Phoenix), còn 10/12 bằng 0. Trung bình cân bằng theo tòa: train 0,002070 điểm (CI 95% [0; 0,006210]); validation 0,014693 [0; 0,029385]. Vì v6 trong các ca này parity với ON, dư địa oracle là trường hợp mà OFF tốt hơn v6. Tại hạn có hiện tượng đó ở Atlanta và Phoenix, không chỉ Atlanta; riêng phần lợi ích đã hồi phục chỉ thấy ở Phoenix.

### Nối dài bổ sung p05 sau hạn

p05 được chọn để nối dài sau khi kết quả hạn gốc đã được xem; đây là phân tích hậu nghiệm riêng và không thay nhãn/gate hay bảng protocol chính. Không có checkpoint, nên OFF và ON được phát lại từ reset cùng cấu hình/seed tới 1.500 bước. Cả hai mảng trace đều khớp từng phần tử với trace gốc qua 780 bước; cả 780 bước prefix đều khớp từng phần tử; full-trace SHA-256 gốc lần lượt bắt đầu `2fcc2ed4` (OFF) và `7d7eff8d` (ON).

Lần đầu đạt tiêu chí hồi phục chung ở bước 918, tức **138 bước (11 giờ 30 phút) sau hạn cũ**, 624 bước sau quyết định tại bước 294. Độ trải trạng thái: bồn 0 K, nhiệt phòng 0,08151 K, khối nhiệt 0,11871 K; đều trong giới hạn khóa. Δ ON−OFF tăng từ **+0,016560 tại hạn** lên **+0,015830 đến hồi phục**. Vì OFF thấp điểm hơn ON, p05 có oracle gain hậu nghiệm 0,015830 trên cửa sổ hồi phục. Tiện nghi có người tích lũy: OFF 0,00002706, ON 0; mỗi nhánh có 319 bước có người. Nhiệt cuối: bồn hai nhánh 337,930 K; trung bình phòng OFF/ON 295,934/295,907 K; trung bình nút khối nhiệt 296,030/295,996 K. Không chạm giới hạn simulator trước hồi phục; replay đã chạy đến 1.500 bước để xác nhận mốc đầu tiên.

Chi tiết và SHA-256 của trace mở rộng nằm ở [`extension-p05/result.json`](../../experiments/energy/world-model-preflush/extension-p05/result.json), trace riêng tại `experiments/energy/world-model-preflush/extension-p05/`. Phần bổ sung này cho thấy dư địa ở Atlanta có thể còn sau hồi phục, nhưng là một ca train được chọn hậu nghiệm, không phải bằng chứng tổng quát.

### Quyết định rule/world model

Tiêu chí thực tế đã khóa trước validation: chỉ chọn rule khi lợi ích trung bình theo tòa train ≥0,005 điểm/buổi, bootstrap 95% không qua 0 và không vi phạm gate tiện nghi. Analyzer khóa lưới điều kiện trước khi xem nhãn. Dừng chọn rule: trong 6 cặp train hồi phục tất cả đều ON tốt hơn OFF; không có cả hai dấu kết quả train cần thiết để phân biệt ngưỡng. Cặp p05 bị kiểm duyệt trong protocol gốc; nối dài hậu nghiệm không được dùng để chọn rule.

Gate pilot world model yêu cầu ≥24 cặp hồi phục (≥12 train, ≥8 validation), ≥3 tòa train, ≥2 validation, ≥4 khí hậu phủ chung và có ngữ cảnh lợi/hại trên mỗi tập. Kết quả có 9/24, gồm 6 train và 3 validation; điều kiện số lượng chưa đạt. Pilot chưa đủ. Bổ sung cần thêm buổi trên tòa/khí hậu validation và ca train có dấu hiệu OFF tốt hơn v6 đã được chọn trước, đồng thời giữ độc lập theo tòa. Thử nghiệm nhị phân không xác định thời lượng preflush tối ưu.

## Tái lập

```powershell
$python = 'starter-kit/.venv-preflush/Scripts/python.exe'
& $python -X utf8 -u -m research.energy.world_model_preflush.run --starter starter-kit --output experiments/energy/world-model-preflush/traces-v2 --case p10 --case p11 --case p12
& $python -X utf8 -m research.energy.world_model_preflush.analyze --traces experiments/energy/world-model-preflush/traces-v2 --output experiments/energy/world-model-preflush/analysis-final
& $python -X utf8 -u -m research.energy.world_model_preflush.extend_p05
```

Trace p05 mở rộng và mọi trace v2 được giữ riêng trên máy; không nộp Kaggle.
