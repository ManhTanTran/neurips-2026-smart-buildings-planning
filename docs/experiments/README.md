# Sổ thử nghiệm HVAC

Mỗi hướng có một phiếu ghi giả thuyết, đối chứng, kết quả và quyết định. Điểm Kaggle thấp hơn là tốt hơn. Bản nền cho các phép thử mới là **v6 Rule (0.00941)**. v6 ML cũng đạt 0.00941 ở độ chính xác hiển thị. v3 CMA và v8 coil cùng đạt 0.00944, v4 đạt 0.00953. [Toàn bộ lượt nộp và trạng thái Kaggle ngày 10/12](kaggle-results.md) · [Lịch sử phiên bản](../VERSIONS.md)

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

### Khi có kết quả

1. Mở đúng phiếu và thêm dòng có ngày vào nhật ký. Với kết quả local, ghi tên tập, số ca, đối chứng, chênh lệch và đường dẫn báo cáo hoặc commit khi có. Với Kaggle, ghi đúng ứng viên, phiên bản notebook, submission ID và điểm hiển thị.
2. Ghi kết luận và việc tiếp theo trên cùng phiếu. Nếu phép thử dừng, giữ nguyên các dòng cũ để thấy lý do. Ghi riêng từng ứng viên nếu cùng một thí nghiệm có hai notebook.
3. Khi kết quả thuộc một phiên bản đã đăng ký, cập nhật nguồn `hvac/versions.json` và chạy `python -m tools.update_versions` từ gốc repo để đồng bộ các bảng phiên bản. Thêm hướng mới bằng cách sao chép [mẫu phiếu](template.md) và thêm một dòng vào bảng tương ứng. Sau khi sửa bảng phương pháp, chạy cùng lệnh trên để đồng bộ README gốc.

### Ý tưởng chờ triển khai

- **V3 + trung bình động.** Tạm hoãn sau khi thử nghiệm trên v4 trượt dev. V3 chưa được chấm riêng.

## Các phase dự kiến trên nền v6 Rule

| Thứ tự | Thử nghiệm | Đối chứng và điều kiện đi tiếp |
|---|---|---|
| 1 | [RLS và prior hình học theo phòng](v6-geometry-rls.md) | Đã chạy pilot. Cả hai ứng viên trượt ngưỡng tiện nghi ở Denver. |
| 2 | [Áp suất quạt trung gian trên v6 Rule](v6-fan-pressure.md) | Đã chạy ba cặp. Dừng vì vượt dung sai tiện nghi. |
| 3 | Nhiệt độ gió cấp trung gian sau preflush. | Ưu tiên thấp. Chỉ chạy nếu bản ghi cho thấy preflush đổi trạng thái nhiệt và tạo cơ hội chọn lệnh khác. Đối chiếu Denver có kích hoạt với ca ít kích hoạt. |
| 4 | ML chọn buổi sáng nên preflush. | Chỉ mở khi có dữ liệu ghép cặp đủ cả những buổi bật có lợi và có hại. Tách tòa train/validation, so trực tiếp với quy tắc v6 vì v6 ML hiện hòa điểm Kaggle. |

**v10 PW và v6 Rule cùng đạt 0.00941** ở độ chính xác hiển thị. Giữ v6 Rule làm nền; bồn Phoenix 8 của PW lệch 6,156 K cuối pilot.

**Các hướng đã dừng.** Ridge trên v4 trượt đánh giá ngoại tuyến; trung bình động trên v4 tăng điểm dev 0,107%. CMA-ES lượt 2 trên v4 giảm điểm dev 0,195% nhưng phạt tiện nghi tăng bằng 78,71% phần tiết kiệm (trần 25%). Xem các phiếu phía trên cho P4.5, nhiệt độ gió cấp trên v3 và dừng preflush sớm trên v6.

**Kết quả cuối 10/12/2026:** hoàn tất 12/12 trace. Chín cặp hồi phục theo hạn gốc, ba bị kiểm duyệt. `v6−min(ON,OFF)` sau hồi phục chỉ dương ở p10 validation/Phoenix (0,023607); tại hạn dương ở p05 train/Atlanta và p10 validation/Phoenix. Rule không chọn vì train hồi phục chỉ có dấu lợi, chưa đủ 24 cặp cho world model. p05 nối dài hậu nghiệm đạt hồi phục bước 918, Δ giảm +0,016560 → +0,015830; báo riêng, không đổi nhãn chính. [Báo cáo và bảng](../../reports/energy/world_model_preflush.md).
