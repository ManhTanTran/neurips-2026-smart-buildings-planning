# Đối chứng 30 ngày cho Smooth giữ bồn 2 giờ

Ứng viên dùng `SmoothRefinedRecoveryPolicy` với `HOLD_STEPS=24` và `COAST_AFTER_EXPIRY=False`. Mức sàn bồn theo cấu hình gốc của Smooth là 320 K. Hai thay đổi đi cùng nhau có tác dụng trong phép thử qua đêm. [Thí nghiệm tách từng thay đổi](../cold_tank_ablation/README.md)

## Thiết kế

- Dùng ba tòa nhà sinh sẵn chưa tham gia các phép thử ColdTank. Các ca là `building_0613/denver_1` bắt đầu 15/01/2023, `building_0633/fairbanks_6` bắt đầu 30/07/2023 và `building_0615/phoenix_7` bắt đầu 08/10/2023. Đây là tập kiểm tra cho ứng viên Smooth. Bộ kịch bản D5 của repo vẫn dành cho kiểm định cuối.
- Mỗi cặp dùng đúng `SaturatedHotLoopPolicy` của notebook Nov14 làm đối chứng và chạy riêng từ trạng thái ban đầu. Hai lượt có cùng mã simulator, cấu hình, thời tiết, trạng thái ban đầu và chuỗi số người với seed 41031. Mỗi lượt có 8.640 bước năm phút.
- Điểm 30 ngày là trung bình trị tuyệt đối của reward mỗi bước. Các lần hâm bồn trong 30 ngày đã nằm trong chi phí năng lượng và carbon của reward chính thức. Báo cáo ghi riêng gas tiêu thụ và chi phí gas.
- Sau bước 8.640, chạy thêm 24 bước với cùng bộ điều khiển Smooth cho phòng và cùng mục tiêu bồn 350 K. Hai bồn phải đạt cùng mục tiêu trong ±0,01 K. Điểm có nạp cuối tính trên toàn bộ 8.664 bước, bên cạnh điểm 30 ngày theo thời lượng chấm. Gas hai giờ cuối gồm cả hâm bồn và nhiệt cấp cho các phòng.
- Mốc để đề xuất nộp thử là giảm điểm trung bình ít nhất 0.00001 cả trước và sau khi tính nạp cuối, thắng theo cả hai cách tính ở ít nhất hai trong ba tòa nhà, và mức tăng điểm lớn nhất sau nạp cuối tối đa 0.00001. Đây là tiêu chí thực dụng cho ba ca local, tính theo cùng độ phân giải năm chữ số thập phân của điểm Kaggle từng quan sát.

## Kết quả

Sáu lượt đã chạy đủ 8.640 bước và thêm 24 bước nạp cuối. Trạng thái ban đầu, dấu kiểm dữ liệu mô phỏng và chuỗi số người khớp trong từng cặp. Mọi bồn đều kết thúc ở 350 K. Bản simulator local là commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`. [Số liệu ghép cặp](results.csv)

| Tòa nhà và thời tiết | Hot Loop 30 ngày | Smooth 30 ngày | Δ điểm 30 ngày | Δ điểm tính cả nạp cuối |
| --- | ---: | ---: | ---: | ---: |
| `building_0613/denver_1` | 0.01730092 | 0.01596137 | −0.00133955 | −0.00135720 |
| `building_0633/fairbanks_6` | 0.00204857 | 0.00198687 | −0.00006170 | −0.00004311 |
| `building_0615/phoenix_7` | 0.00788405 | 0.00784125 | −0.00004280 | −0.00002175 |
| **Trung bình** | **0.00907785** | **0.00859650** | **−0.00048135** | **−0.00047402** |

Điểm giảm 5,30% trên 30 ngày và 5,19% sau khi tính nạp cuối. Điểm có nạp cuối trung bình là 0.00914222 cho Hot Loop và 0.00866820 cho Smooth. Smooth thắng 3/3 cặp theo cả hai cách tính. Trong 90 ngày theo từng tòa nhà, Smooth có 59 ngày điểm thấp hơn, 17 ngày hòa và 14 ngày cao hơn.

| Smooth trừ Hot Loop | Gas 30 ngày (kWh) | Gas nạp cuối (kWh) | Gas cả lượt (kWh) | Chi phí gas cả lượt (USD) |
| --- | ---: | ---: | ---: | ---: |
| Denver | +675,81 | −43,46 | +632,35 | +18,67 |
| Fairbanks | −173,70 | +50,18 | −123,52 | −2,85 |
| Phoenix | −143,44 | +69,49 | −73,95 | −1,73 |

Denver đóng góp khoảng 95% mức giảm điểm ghép cặp sau nạp cuối. Ở đây, phần phạt tiện nghi giảm 0.00179571 mỗi bước tính trung bình trên cả lượt, bù cho mức tăng 0.00017501 của phần phạt năng lượng và 0.00026350 của phần phạt carbon. Ở Fairbanks và Phoenix, Smooth vẫn tiết kiệm gas và hạ điểm sau khi bù nhiệt bồn.

Kết quả đạt tiêu chí local để nộp thử. Mức giảm điểm ở Denver chiếm phần lớn kết quả. Bảng trên đo ở ba tòa nhà sinh sẵn dùng cùng simulator local. Cần lượt chấm Kaggle để biết Smooth có vượt mốc 0.01001 của Hot Loop hay không.

Chạy lại từ thư mục gốc repo.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& '../.venv-r2/Scripts/python.exe' -X utf8 -u -m research.occupancy.validate_smooth_two_hour --workers 3
```
