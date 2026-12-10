# Sổ thử nghiệm HVAC

Mỗi hướng có một phiếu ghi giả thuyết, đối chứng, kết quả và quyết định. Điểm Kaggle thấp hơn là tốt hơn. Bản nền cho các phép thử mới là **v6 Rule (0.00941)**. v6 ML cũng đạt 0.00941 ở độ chính xác hiển thị. v3 CMA và v8 coil cùng đạt 0.00944, v4 đạt 0.00953. [Toàn bộ lượt nộp và trạng thái Kaggle ngày 10/12](kaggle-results.md) · [Lịch sử phiên bản](../VERSIONS.md)

| Phiếu | Bản nền | Câu hỏi cần trả lời |
|---|---|---|
| [Nhận biết phòng trống buổi chiều](occupancy-3k.md) · Dừng ở pilot | v3 CMA | Sau hồi phục, điểm giảm 1,921% trên hai ca. Phạt tiện nghi bằng 42,60% phần tiết kiệm, vượt trần 25%. |
| [Trung bình động phần dư nhiệt](moving-average-v4.md) | v4 | Loại sau 14 cặp dev. Điểm tăng 0,107% và phạt tiện nghi tăng. |
| [Làm mát trước giờ bằng gió ngoài](preflush.md) | v3 CMA | B và C đều đạt **0.00941** trên Kaggle. Chọn B làm mốc tiếp theo. |
| [Nước nóng theo tải coil](coil-hot-water.md) · Đã chấm | v3 CMA | Gas Atlanta giảm 1,134% sau hồi phục, tiện nghi đạt ngưỡng và điểm hai ca giảm 0,118%. Kaggle #59613608 đạt 0.00944, bằng v3 CMA. |
| [Áp suất quạt trung gian](fan-pressure.md) · Chờ Kaggle | v3 CMA | Đạt pilot ba ca. Điện quạt giảm 0,541 kWh/ca, điểm giảm 0,0353%, tiện nghi đạt dung sai. Kaggle đã nhận bài #59625098. |
| [Làm mát trước giờ + nước nóng theo tải coil](preflush-coil-hot-water.md) · Chờ Kaggle | v3 CMA | PW giảm điểm đã bù 0,057% so với P và 0,225% so với W. Bồn Phoenix 8 còn chênh 6,156 K cuối pilot. |
| [Nhiệt độ gió cấp trung gian](../../reports/energy/sat_and_cold_stop.md) · Dừng ở pilot | v3 CMA | Atlanta hòa, Denver tăng điểm 0,026%, Phoenix giảm 0,00015%. |
| [Dừng preflush theo xu hướng phòng lạnh nhất](../../reports/energy/sat_and_cold_stop.md) · Dừng ở pilot | v6_rule (B) | Denver tăng điểm 0,491%, Phoenix hòa. |

### Khi có kết quả

1. Mở đúng phiếu và thêm dòng có ngày vào nhật ký. Với kết quả local, ghi tên tập, số ca, đối chứng, chênh lệch và đường dẫn báo cáo hoặc commit khi có. Với Kaggle, ghi đúng ứng viên, phiên bản notebook, submission ID và điểm hiển thị.
2. Ghi kết luận và việc tiếp theo trên cùng phiếu. Nếu phép thử dừng, giữ nguyên các dòng cũ để thấy lý do. Ghi riêng từng ứng viên nếu cùng một thí nghiệm có hai notebook.
3. Khi kết quả thuộc một phiên bản đã đăng ký, cập nhật nguồn `hvac/versions.json` và chạy `python -m tools.update_versions` từ gốc repo để đồng bộ các bảng phiên bản. Thêm hướng mới bằng cách sao chép [mẫu phiếu](template.md) và thêm một dòng vào bảng trên.

### Ý tưởng chờ triển khai

- **V3 + trung bình động.** Tạm hoãn sau khi thử nghiệm trên v4 trượt dev. V3 chưa được chấm riêng.

## Các phase dự kiến trên nền v6 Rule

| Thứ tự | Thử nghiệm | Đối chứng và điều kiện đi tiếp |
|---|---|---|
| 1 | Khởi tạo tham số nhiệt từng phòng từ hình học, sau đó cập nhật trực tuyến bằng RLS. | Giữ quy tắc preflush của v6. Trên cùng ca và seed, đo số bước đổi lệnh, điểm, tiện nghi và hồi phục. Nhánh ML cũ đã thử trên HBD; cần đo riêng phần đóng góp trên v6. |
| 2 | Áp suất quạt trung gian sau preflush. | Chờ điểm v9 so với v3 (0.00944). Nếu có tín hiệu, so v6 Rule với v6 Rule + áp suất trung gian trên ca có tải quạt và một ca đối chứng. Tách điện quạt khỏi tổng điểm. |
| 3 | Nhiệt độ gió cấp trung gian sau preflush. | Ưu tiên thấp. Chỉ chạy nếu bản ghi cho thấy preflush đổi trạng thái nhiệt và tạo cơ hội chọn lệnh khác. Đối chiếu Denver có kích hoạt với ca ít kích hoạt. |
| 4 | ML chọn buổi sáng nên preflush. | Chỉ mở khi có dữ liệu ghép cặp đủ cả những buổi bật có lợi và có hại. Tách tòa train/validation, so trực tiếp với quy tắc v6 vì v6 ML hiện hòa điểm Kaggle. |

Theo dõi riêng **v10 PW** so với v6 Rule (0.00941). Đây đã là bài ghép preflush + coil. Khi có điểm, ghi kèm chênh nhiệt bồn cuối pilot 6,156 K. Các phase trên là đề xuất, chưa có kết quả trên nền v6 Rule cho các cấu hình này.

**Các hướng đã dừng.** Ridge trên v4 trượt đánh giá ngoại tuyến; trung bình động trên v4 tăng điểm dev 0,107%. CMA-ES lượt 2 trên v4 giảm điểm dev 0,195% nhưng phạt tiện nghi tăng bằng 78,71% phần tiết kiệm (trần 25%). Xem các phiếu phía trên cho P4.5, nhiệt độ gió cấp trên v3 và dừng preflush sớm trên v6.
