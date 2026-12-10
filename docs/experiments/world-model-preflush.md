# Dữ liệu bật/tắt preflush cho world model

**Kết quả hiện tại.** Đã chấm đủ 12/12 cặp; 9 hồi phục trong hạn. Chưa đạt ngưỡng mở pilot world model. [Kết quả cuối và phần nối dài Atlanta](../../reports/energy/world_model_preflush.md)

## Kiểm kê trước khi thu thêm

Kiểm kê ngày 10/12/2026. Một mẫu là một buổi sáng có hai quỹ đạo cùng trạng thái trước quyết định, lệnh bật/tắt khác nhau và kết quả qua hồi phục.

| Tòa và ca | Cặp đối chứng | Bằng chứng trong tệp đã lưu | Dùng được cho việc gì |
|---|---|---|---|
| Tòa 8, Denver 6 | v3 / v6 Rule, 864 bước | Hash quan sát đầu và lịch người khớp. Rule hoạt động 81 bước, điểm cả lượt 0,00369751 → 0,00360822. JSON đếm 14 đoạn hoạt động liên tiếp. | Xác nhận lợi ích toàn ca. Thiếu chuỗi cảm biến/lệnh theo bước trong JSON để tách và chấm từng buổi sáng. |
| Tòa 8, Phoenix 4 | v3 / v6 Rule, 864 bước | Hai nhánh cùng điểm, 0 bước hoạt động. | Ca kiểm tra khi quy tắc giữ tắt. |
| Tòa 4, Phoenix 8 | A (v3) / P (v6 Rule), 2.016 bước | Quan sát khớp tới bước 534, nơi lệnh bắt đầu khác. Nhiệt ngoài trời và lịch người khớp cả lượt. Có 30 bước preflush trực tiếp trong một chu kỳ 31/10. | **Một buổi sáng có can thiệp**, đủ trace. Chênh P−A trước bù nhiệt là −0,00002601 điểm/bước, trung bình cả lượt. |
| Tòa 8, Phoenix 4 | A / P, 2.016 bước | Trace đủ, toàn bộ lệnh liên tục và rời rạc khớp. | Đối chứng âm, 0 buổi thực sự đổi lệnh. |

**Cách kiểm tra.** Trong checkout pilot PW, đọc A.npz và P.npz theo từng ca dưới `experiments/energy/preflush-coil/run-recovery-confirmed/`. Đối chiếu lệnh, quan sát, thời tiết, lịch người, điểm thành phần và cờ `p_effect`. Quan sát P ở bản 1.152 bước khớp tiền tố bản 2.016 bước trên cả hai ca. W/PW dùng cùng chu kỳ với can thiệp coil. Các JSON sàng lọc ca lưu thống kê P hoặc P/W. Những dữ liệu này không tạo thêm buổi sáng A/P độc lập. Trong thư mục pilot v6, kiểm tra `experiments/energy/preflush/pilot_denver_recovery.json`, `pilot_phoenix_recovery.json` và các lần chạy cùng ca, seed 72001. Mỗi đoạn bật liên tiếp, mỗi bước 5 phút và mỗi lần ghi lại cùng một lượt đều có thể thuộc cùng một buổi sáng. [Báo cáo PW](../../reports/energy/preflush_coil_pilot.md) · [Manifest](../../experiments/energy/preflush-coil/manifest.json) · [Phiếu v6](preflush.md)

**Quyết định.** Dữ liệu đã tìm thấy đủ để kiểm tra bộ đọc và cách tính điểm. Một buổi sáng có can thiệp, thiếu ca bật gây hại có đủ hai trace, chưa đủ để huấn luyện và kiểm định trên tòa giữ lại. Nhãn Phase 5 cũ đo tác động của thay đổi nhiệt độ phòng trong mô hình RC; mục tiêu ở đây là kết quả simulator khi thay đổi lệnh preflush. [Thiết kế Phase 5](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/b2598ab/reports/phase5_value_guided_adp.md)

**Đợt thu tiếp theo.** Chọn nhiều tòa và khí hậu, dành riêng tòa kiểm định. Từ cùng lịch sử trước quyết định, chạy bật/tắt đúng một buổi sáng, sau đó trả về cùng quy tắc và theo dõi hết hồi phục. Lưu quan sát công khai, lệnh thực, điểm tiện nghi/năng lượng/carbon và trạng thái nhiệt cuối kỳ. Kiểm tra phân bố các buổi bật có lợi, có hại và gần hòa trước khi so world model với v6 Rule.

## Đợt thu ghép cặp v2

Ngày 10/12/2026, khóa 12 buổi sáng trong bốn trạm của public train, trên sáu tòa. Tòa 1, 4, 7, 8 dùng để chọn quy tắc. Tòa 2 và 5 giữ lại để kiểm tra. Mỗi nhánh khởi tạo sạch và phát lại đến thời điểm ra lệnh. Can thiệp chỉ có hiệu lực trong buổi mục tiêu. Mốc hồi phục dùng cùng một cửa sổ cho ON, OFF và v6, đo nhiệt bồn, nhiệt độ phòng, khối nhiệt và cả ca có người. [Manifest đã khóa](../../experiments/energy/world-model-preflush/manifest.json) · [Tái lập và schema](../../experiments/energy/world-model-preflush/README.md)

Mốc sàng lọc v1 dùng dữ liệu thời tiết đến 03:00, muộn hơn thời điểm v6 có thể bắt đầu lúc 02:30. V2 sàng lọc đến 02:00, giữ 11 buổi và đổi Phoenix của tòa 5 từ 21/02 sang 22/02. Toàn bộ nhãn chính thức thu theo v2. [Bản khóa v2](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/commit/cfe3910)

## Nối dài p05 (phân tích bổ sung hậu nghiệm)

Sau khi xem kết quả hạn gốc, p05 được phát lại từ reset qua hạn để tìm hồi phục chung. Hai tiền tố 780 bước đầu khớp từng phần tử với trace gốc. Hồi phục đầu tiên ở bước 918 (+138 bước sau hạn): Δ ON−OFF giảm từ +0,016560 tại hạn xuống +0,015830; OFF vẫn thấp điểm hơn. Độ trải bồn/phòng/khối nhiệt 0/0,0815/0,1187 K; tiện nghi có người 0,0000271 OFF và 0 ON, 319 bước có người mỗi nhánh. Đây là một ca train Atlanta được chọn sau kết quả, không sửa nhãn censored của giao thức gốc và không dùng chọn rule. Chi tiết trong [báo cáo](../../reports/energy/world_model_preflush.md) và [kết quả nối dài](../../experiments/energy/world-model-preflush/extension-p05/result.json).
