# Sổ thử nghiệm HVAC

Mỗi hướng có một phiếu ghi giả thuyết, đối chứng, kết quả và quyết định. Điểm Kaggle thấp hơn là tốt hơn. Các bản nền đã chấm gồm v3 CMA **0.00944** và v4 **0.00953**. [Lịch sử phiên bản](../VERSIONS.md)

| Phiếu | Bản nền | Câu hỏi cần trả lời |
|---|---|---|
| [Nhận biết phòng trống buổi chiều](occupancy-3k.md) · Dừng ở pilot | v3 CMA | Sau hồi phục, điểm giảm 1,921% trên hai ca. Phạt tiện nghi bằng 42,60% phần tiết kiệm, vượt trần 25%. |
| [Trung bình động phần dư nhiệt](moving-average-v4.md) | v4 | Loại sau 14 cặp dev. Điểm tăng 0,107% và phạt tiện nghi tăng. |
| [Làm mát trước giờ bằng gió ngoài](preflush.md) | v3 CMA | B và C đều đạt **0.00941** trên Kaggle. Chọn B làm mốc tiếp theo. |
| [Nước nóng theo tải coil](coil-hot-water.md) · Đã chấm | v3 CMA | Gas Atlanta giảm 1,134% sau hồi phục, tiện nghi đạt ngưỡng và điểm hai ca giảm 0,118%. Kaggle #59613608 đạt 0.00944, bằng v3 CMA. |
| [Áp suất quạt trung gian](fan-pressure.md) · Chờ Kaggle | v3 CMA | Đạt pilot ba ca. Điện quạt giảm 0,541 kWh/ca, điểm giảm 0,0353%, tiện nghi đạt dung sai. Kaggle đã nhận bài #59625098. |
| [Làm mát trước giờ + nước nóng theo tải coil](preflush-coil-hot-water.md) · Chuẩn bị nộp Kaggle | v3 CMA | PW giảm điểm đã bù 0,057% so với P và 0,225% so với W. Bồn Phoenix 8 còn chênh 6,156 K cuối pilot. |
| [Nhiệt độ gió cấp trung gian](../../reports/energy/sat_and_cold_stop.md) · Dừng ở pilot | v3 CMA | Atlanta hòa, Denver tăng điểm 0,026%, Phoenix giảm 0,00015%. |
| [Dừng preflush theo xu hướng phòng lạnh nhất](../../reports/energy/sat_and_cold_stop.md) · Dừng ở pilot | v6_rule (B) | Denver tăng điểm 0,491%, Phoenix hòa. |

### Khi có kết quả

1. Mở đúng phiếu và thêm dòng có ngày vào nhật ký. Với kết quả local, ghi tên tập, số ca, đối chứng, chênh lệch và đường dẫn báo cáo hoặc commit khi có. Với Kaggle, ghi đúng ứng viên, phiên bản notebook, submission ID và điểm hiển thị.
2. Ghi kết luận và việc tiếp theo trên cùng phiếu. Nếu phép thử dừng, giữ nguyên các dòng cũ để thấy lý do. Ghi riêng từng ứng viên nếu cùng một thí nghiệm có hai notebook.
3. Khi kết quả thuộc một phiên bản đã đăng ký, cập nhật nguồn `hvac/versions.json` và chạy `python -m tools.update_versions` từ gốc repo để đồng bộ các bảng phiên bản. Thêm hướng mới bằng cách sao chép [mẫu phiếu](template.md) và thêm một dòng vào bảng trên.

### Ý tưởng chờ triển khai

- **V3 + trung bình động.** Tạm hoãn sau khi thử nghiệm trên v4 trượt dev. V3 chưa được chấm riêng.
