# Sổ thử nghiệm HVAC

Mỗi hướng có một phiếu ghi giả thuyết, đối chứng, kết quả và quyết định. Điểm Kaggle thấp hơn là tốt hơn. Bản nền cho các phép thử mới là **v6 Rule (0.00941)**. v6 ML cũng đạt 0.00941 ở độ chính xác hiển thị. v3 CMA và v8 coil cùng đạt 0.00944, v4 đạt 0.00953. [Toàn bộ lượt nộp và trạng thái Kaggle ngày 10/12](kaggle-results.md) · [Lịch sử phiên bản](../VERSIONS.md)

## Kết quả các phiên bản

Đọc theo thứ tự **kiểm tra lệnh → pilot qua hồi phục → dev nếu có → Kaggle**. Mỗi dòng ghi tập chấm thực tế. Tỷ lệ phần trăm local dùng bản cha của dòng đó làm đối chứng, trừ khi ghi rõ phép so. Dấu — ở cột Kaggle nghĩa là chưa có điểm công khai cho ứng viên đó.

<!-- methods:start -->
| Phương pháp | Bản cha | Kết quả local (điểm thấp hơn tốt hơn) | Kaggle | Quyết định |
|---|---|---|---:|---|
| [v3 · Tối ưu CMA-ES](../../reports/versions/v3.md) | v2 | Dev 14 cặp −1,594% | 0.00944 | Đối chứng cho các nhánh từ v3 |
| [v4 · Tắt AHU cuối ca](../../reports/versions/v4.md) | v3 | Dev 14 cặp −0,128% | 0.00953 | Cải thiện dev, điểm Kaggle cao hơn v3 |
| [v6 Rule · Làm mát trước giờ](preflush.md) | v3 | Pilot Denver −2,41%; Phoenix 4 hòa | **0.00941** | **Nền cho thử nghiệm mới** |
| [v6 ML · Học thời điểm làm mát](preflush.md) | v3 | Pilot Denver −2,13%; Phoenix 4 hòa | **0.00941** | Hòa Rule ở độ chính xác hiển thị |
| [v8 · Nước nóng theo tải coil](coil-hot-water.md) | v3 | Pilot 2 ca −0,118%; gas Atlanta −1,134% | 0.00944 | Đối chứng cho bản ghép |
| [v9 · Áp suất quạt trung gian](fan-pressure.md) | v3 | Pilot 3 ca −0,0353%; điện quạt −0,541 kWh/ca | 0.00943 | Tốt hơn v3 0,106% |
| [v10 · Preflush + coil](preflush-coil-hot-water.md) | v6 Rule | Pilot 2 ca −0,057% so với Rule sau bù nhiệt; bồn Phoenix 8 lệch 6,156 K | **0.00941** | Hòa v6 Rule ở độ chính xác hiển thị; trượt tiêu chí hồi phục |
| [Geometry Prior + RLS](v6-geometry-rls.md) | v6 Rule | Pilot 3 ca, điểm đã bù B−A +0,303%, C−A +0,165%, C−B -0,138% | — | Dừng vì phạt tiện nghi ở Denver |
| [Áp suất quạt trung gian trên v6 Rule](v6-fan-pressure.md) | v6 Rule | Pilot 3 cặp −0,176408 kWh quạt/ca, −1,41098e−06 điểm/bước | — | Dừng vì vượt dung sai tiện nghi |
<!-- methods:end -->

### Các thử nghiệm dừng trước khi nộp

| Thay đổi | Bản cha | Lý do dừng |
|---|---|---|
| [Nới 3 K cho phòng trống](occupancy-3k.md) | v3 | Điểm sau hồi phục −1,921% trên 2 ca; phạt tiện nghi bằng 42,60% phần tiết kiệm, vượt trần 25%. |
| [Trung bình động phần dư nhiệt](moving-average-v4.md) | v4 | Dev 14 cặp +0,107%; phạt tiện nghi tăng. |
| [Nhiệt độ gió cấp trung gian](../../reports/energy/sat_and_cold_stop.md) | v3 | Atlanta hòa, Denver +0,026%, Phoenix −0,00015%. |
| [Dừng preflush sớm](../../reports/energy/sat_and_cold_stop.md) | v6 Rule | Denver +0,491%, Phoenix hòa. |

[Kiểm kê dữ liệu bật/tắt preflush cho world model](world-model-preflush.md)

## Quyết định theo từng bước của pipeline

| Bước cuối đã đạt | Phương pháp | Bằng chứng và quyết định |
|---|---|---|
| Dự báo ngoại tuyến | Ridge sửa dự báo trên v4 | Trượt điều kiện mở vòng kín. Trung bình động được thử riêng và dừng ở dev. |
| Phân tích các buổi bật/tắt | [World model / chọn buổi preflush](../../reports/energy/world_model_preflush.md) | Đủ 12/12 cặp, 9 hồi phục theo hạn gốc. Cả 6 buổi train hồi phục đều có lợi khi bật. Dư địa chỉ xuất hiện ở p10 trên validation (0,023607 điểm tích lũy). Chưa đạt điều kiện 24 cặp hồi phục để thử world model. |
| Pilot trên v6 | [RLS và prior](v6-geometry-rls.md), [áp suất quạt](v6-fan-pressure.md) | Hai hướng đã đóng. RLS tăng điểm; áp suất quạt giảm điện nhưng trượt tiện nghi Fairbanks. |
| Dev trên v4 | [v5 xả bồn](../../reports/versions/v5.md), trung bình động, CMA-ES lượt 2 | v5 gần hòa; trung bình động tăng điểm 0,107%; CMA lượt 2 giảm 0,195% nhưng phạt tiện nghi bằng 78,71% phần tiết kiệm, vượt trần 25%. |
| Kaggle | v6 Rule, v6 ML, v10 PW | Cùng đạt 0.00941 ở độ chính xác hiển thị. Dùng Rule làm đối chứng cho mọi phép ghép mới. |

[Lịch sử các phase Hybrid, MPC, PPO và nhận biết phòng trống](../../README.md#kết-quả-từng-phase) · [Các phép thử E2–E4 và các phiên bản trước v6](../VERSIONS.md)

## Đang chạy và hướng tiếp theo

[Kế hoạch v6: Chat 1 kiểm tra trace và tạo nhãn ngắn/đủ → Chat 2 thử rule → Chat 3 thử ML nếu đủ dữ liệu](ke-hoach-cai-tien-v6.md)

1. **Hoàn thành pilot nhiệt độ gió cấp trung gian trên v6.** Replay Denver đã ghi nhận 43 bước đổi lệnh khi AHU có lưu lượng và điện làm lạnh (cập nhật từ chat thực nghiệm, chờ báo cáo vòng kín). So điểm và tiện nghi qua hồi phục. Kết quả cũ trên v3 thuộc phép so riêng.
2. **Đề xuất kế tiếp: thử thời lượng preflush trên các buổi v6 đã chọn bật.** Phép thử bật/tắt chỉ so hai đầu. Chưa đo liệu chạy ngắn hơn có giữ đủ lợi ích làm mát và tiết kiệm điện quạt hay không. Trên train mới, khóa trước một biến thể giới hạn số bước bật trên mỗi AHU ở mức 75% ngân sách thời gian danh định (xác định từ cấu hình/lịch tại lúc quyết định); nếu v6 không có ngân sách cố định thì dùng trần số bước cố định khóa trên train. Giữ thời điểm bắt đầu, các chốt và bộ điều khiển sau preflush. Trước hết kiểm tra replay có cắt được lệnh quạt thực. Chỉ khi có thì so vòng kín với v6, cùng seed, tính điện quạt, tải lạnh, gas, tiện nghi và tổng điểm qua hồi phục. Dùng tòa mới để xác nhận nếu train đạt.
3. **Giữ p05/p10 làm ca chẩn đoán.** p05 Atlanta nối dài hậu nghiệm vẫn có lợi khi tắt (0,015830 điểm tích lũy) nhưng OFF tăng phạt tiện nghi; p10 Phoenix đã được xem trên validation. Hai ca giúp giải thích cơ chế, tránh dùng để chọn ngưỡng rồi báo lại như kiểm định độc lập. [Số liệu từng buổi](../../reports/energy/world_model_preflush.md)

### Khi có kết quả

1. Mở đúng phiếu và thêm dòng có ngày vào nhật ký. Với kết quả local, ghi tên tập, số ca, đối chứng, chênh lệch và đường dẫn báo cáo hoặc commit khi có. Với Kaggle, ghi đúng ứng viên, phiên bản notebook, submission ID và điểm hiển thị.
2. Ghi kết luận và việc tiếp theo trên cùng phiếu. Nếu phép thử dừng, giữ nguyên các dòng cũ để thấy lý do. Ghi riêng từng ứng viên nếu cùng một thí nghiệm có hai notebook.
3. Khi kết quả thuộc một phiên bản đã đăng ký, cập nhật nguồn `hvac/versions.json` và chạy `python -m tools.update_versions` từ gốc repo để đồng bộ các bảng phiên bản. Thêm hướng mới bằng cách sao chép [mẫu phiếu](template.md) và thêm một dòng vào bảng tương ứng. Sau khi sửa bảng phương pháp, chạy cùng lệnh trên để đồng bộ README gốc.
