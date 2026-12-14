# Dev14 C · Kiểm toán controller và đối soát trace

**Ưu tiên A trên dev14.** Trong 14 ca, A thắng v23c 12 ca, hòa 1 và thua 1. Điểm trung bình giảm 1,3878%. Không phát hiện lỗi ghép controller, lẫn trạng thái làm đổi hành động sau reset hay ghép sai dữ liệu giữa các nhánh. Chưa có bằng chứng rõ rằng thêm D hoặc B vào A tốt hơn A. Kết luận chỉ áp dụng cho gói đã kiểm tra, một seed và 8 tòa trong dev14.

## Kiểm tra mã thực thi

Đọc trực tiếp 7 notebook ở `experiments/v23c/dev14`. Cả bảy cùng SHA-256 gói sau giải nén LZMA `2d6d80d9475dcaeb17ea7020144df704b9a9c9e1ac8f2ff2a7ab21d5a8496fdc`. Các cell cài đặt và chạy khớp nhau, lịch bao phủ đúng 14 ca khác nhau. Kiểm thử chỉ nạp mã Python nhúng và dữ liệu giả hai zone chung AHU. Không gọi simulator, Kaggle API hoặc chạy lại RLS.

- Có ba lớp cùng tên V23c thuộc các module risk, policy, lead. Cả ba trỏ về một V20Policy trong thứ tự kế thừa. Cả sáu instance có đủ tám giá trị g01-02. A dùng chế độ early. AD gọi khởi tạo Margin với D1 rồi khởi tạo LeadPolicy. Khi reset, AD đặt lại early sau chuỗi super. ADB bật Risk bên ngoài AD.
- Đường gọi `_targets` của ADB đi qua Risk → Margin → PreflushControl → V2Policy → CoolingSchedule → HbdSchedule. Khi trả về, A có thể mở khởi động sớm, D chỉ sửa biên khi đã vào giờ tiện nghi và có người, B chỉ siết cận trên trong khởi động. Đường gọi `_dispatch` đi qua Risk → PreflushControl → V2Policy → HbdDispatch. Risk tính thêm kế hoạch tham chiếu bằng HbdDispatch và giữ lệnh tắt nếu kế hoạch gốc tắt AHU.
- Đã xác nhận chuyển đổi tên khi đóng gói. Trong Risk, `risk_events` là danh sách và `risk_minutes` là số phút chờ. Trong Margin, `events` và `minutes` là hai mảng theo zone. Trường gán chung duy nhất giữa ba phần mở rộng là `last_action`, cùng đặt None khi reset. Kiểm thử ép khởi động trước 45 phút với lịch sử phục hồi giả đã kích hoạt A, xác nhận cận trên A bằng AD, ADB siết thêm, bộ đếm B hoạt động và không ghi đè mảng D.
- So sánh từng byte lệnh liên tục và rời rạc qua 180 bước giả. v23c khớp V20 nạp tham số độc lập. ADB tắt hết khớp v23c, ADB tắt B khớp AD, AD tắt D khớp A, AD tắt A khớp D1. Phát lại sau reset trên cùng instance cho kết quả giống hệt ở cả sáu nhánh, không có bước dự phòng. Kiểm thử này kiểm tra hành vi với quan sát hợp lệ, không chứng minh mọi trường chẩn đoán cũ đã bị xóa.
- **AM có đoạn chuyển tiếp.** Sau mốc bốn giờ tính từ đầu giờ tiện nghi, mục tiêu AM về 0, còn D1 chuyển sang −0,015 K. Nếu đang ở +0,025 K và vẫn đủ điều kiện, AM thực tế còn +0,015 rồi +0,005 K trong hai bước trước khi về 0 do giới hạn 0,01 K/bước. Không diễn giải AM là tắt tức thời.

## Toàn vẹn dữ liệu

Cả 7 ZIP có CRC hợp lệ và đúng 12 JSON cùng 12 NPZ mỗi lô. Đã so `cases.json` nhúng với bản ngoài, kiểm tra 28 SHA bản đồ và 14 SHA config.gin sau khi phục hồi ba đường dẫn từ output_base_dir trong YAML. YAML không có SHA riêng trong cases.json. Phiên bản, case, arm, seed 71004 và 8.640 bước đều đúng.

Đã kiểm tra 84 lượt, tổng cộng 725.760 bước. Trong từng ca, sáu nhánh khớp initial_sha, occupancy_sha, zone_sha, giờ, thứ và chuỗi tổng người. Tái tạo SHA-256 từ mảng people kiểu float64 little-endian khớp occupancy_sha ở 84/84 lượt. NPZ không lưu quan sát đầu, chuỗi người riêng từng zone hoặc vector lệnh, nên initial_sha, zone_sha và action_sha chỉ được đối chiếu giữa các biên nhận. Khi SHA lệnh bằng nhau, cả 16 mảng trace đều bằng nhau. Tại 0610/denver_1, không có bước đổi lịch A, lệnh A trùng v23c và lệnh AD, ADB trùng D1.

Từng mảng có đủ 8.640 giá trị hữu hạn. Điểm từ abs(mean(trace.score)) với trace.score = −reward khớp JSON ở 84/84 lượt, sai lệch lớn nhất bằng 0. Tổng energy, carbon và comfort lệch −reward tối đa 5,96 × 10⁻⁸ mỗi bước, đạt dung sai của bộ chấm. Đã đối chiếu trung bình từng thành phần, tổng lạnh/nóng, nhiệt độ tối thiểu và quan hệ cold + hot = deviation_people.

## Điểm tính lại

Trung bình đều trên 14 ca. Δ% tính từ tỷ số hai trung bình. Khoảng 95% lấy mẫu lại ghép cặp theo 8 tòa 20.000 lần với seed 71004, giữ các ca cùng tòa trong cùng khối.

| Nhánh | Điểm | Δ so với v23c | Khoảng 95% của Δ | Thắng / hòa / thua |
|---|---:|---:|---:|---:|
| v23c | 0,0090406285 | — | — | — |
| A | 0,0089151624 | −1,3878% | −2,1193% đến −0,5295% | 12 / 1 / 1 |
| ADB | 0,0089224491 | −1,3072% | −2,0030% đến −0,4574% | 12 / 0 / 2 |
| AD | 0,0089230555 | −1,3005% | −1,9997% đến −0,3708% | 12 / 0 / 2 |
| D1 | 0,0090346601 | −0,0660% | −0,0973% đến −0,0400% | 12 / 0 / 2 |
| AM | 0,0090368238 | −0,0421% | −0,0743% đến −0,0087% | 10 / 0 / 4 |

A giảm trung bình 0,0000857394 năng lượng, 0,0000212561 carbon và 0,0000184706 tiện nghi so với v23c. A cải thiện ở 7/8 tòa theo trung bình các ca từng tòa. Lần lượt bỏ từng tòa vẫn giảm 1,1375–1,8237%. Ca A xấu nhất là 0610/phoenix_7, tăng 0,0000364041.

| Phép ghép | Δ so với nhánh sau | Khoảng 95% | Thắng / hòa / thua |
|---|---:|---:|---:|
| AD − A | +0,08854% | −0,07953% đến +0,21121% | 9 / 0 / 5 |
| ADB − A | +0,08173% | −0,01949% đến +0,18168% | 8 / 0 / 6 |
| ADB − AD | −0,00680% | −0,13782% đến +0,13536% | 2 / 1 / 11 |
| AM − D1 | +0,02395% | −0,00337% đến +0,04811% | 3 / 0 / 11 |

AD thắng A ở 9 ca nhưng tăng mạnh tại 0610/phoenix_7 và 0630/singapore_2, lần lượt +0,00007633 và +0,00007578. Chi phí tiện nghi trung bình tăng 0,00000878, vượt phần giảm năng lượng và carbon. B bù lại trên hai ca này nhưng thua AD ở 11 ca khác. ADB có tiện nghi trung bình tốt hơn A khoảng 0,00000136, đổi lại năng lượng và carbon tăng tổng cộng khoảng 0,00000864. Các khoảng so sánh ghép đều chứa 0. Đây là kết quả vòng kín, khác biệt có thể tiếp tục sau khi can thiệp ngừng. Không dùng số bước thay đổi lịch để suy ra số lệnh B đã can thiệp vì biên nhận không lưu bộ đếm riêng của B.

## Tái lập

Chạy `python -X utf8 research/energy/v23c_rls/audit_dev14_C.py` từ gốc worktree với Python 3.11+, NumPy và PyYAML. Mã đọc dữ liệu tại đường dẫn trên, không thay đổi nguồn. [CSV 84 lượt](dev14_C.csv) lưu điểm, thành phần, SHA, số bước đổi lịch, số zone-bước đổi biên và chênh lệch với nhánh so sánh. `first_score_diff` đánh số từ 0, giá trị −1 nếu toàn bộ điểm từng bước trùng nhau. [Mã kiểm toán](../../research/energy/v23c_rls/audit_dev14_C.py).
