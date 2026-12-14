# Tách các thay đổi của ColdTank

Thử nghiệm so sánh với `SaturatedHotLoopPolicy` từ notebook Hot Loop Nov14. Kết quả P0 trước đó gộp việc bỏ hai cơ chế của Hot Loop với thay đổi ba tham số. Các lượt ở đây giữ cùng điểm xuất phát để đo riêng từng cơ chế và tương tác giữa các tham số. [Mã ColdTank](../../../research/occupancy/base_policy.py) · [Kết quả P0](../p0.md)

## Thiết kế phép thử

- Hai kịch bản là `building_train_8/fairbanks_8` (ca P0 có cải thiện lớn nhất) và `building_train_4/denver_2` (ngoài nhóm hai tòa nhà P0). Hot Loop tạo trạng thái vào 18:30 ngày đầu tiên có lịch tiện nghi. Mỗi nhánh sao chép trạng thái nhiệt, bồn, lịch sử bộ điều khiển và trạng thái ngẫu nhiên. Hai lượt Hot Loop từ bản sao phải khớp từng byte ở lệnh và quan sát, cùng reward qua 12 bước.
- Bốn cấu hình kiểm tra kiến trúc điều khiển gồm Hot Loop gốc, bỏ tăng lưu lượng tuần hoàn, bỏ dự trữ bồn ở 348–350 K cùng logic điều phối nước bên dưới, và bỏ cả hai để dùng `SmoothRefinedRecoveryPolicy`.
- Trên Smooth, đo đủ tổ hợp của ba thay đổi. `HOLD_STEPS` từ 864 xuống 24 (72 giờ xuống 2 giờ), `COAST_AFTER_EXPIRY` từ bật sang tắt (giữ theo nhiệt độ bồn đo được sau khi hết hạn sang yêu cầu 310 K), và `MIN_HEATING_TARGET_K` từ 320 xuống 310 K. `smooth_111` là ColdTank. Ba chữ số lần lượt bật ba thay đổi theo thứ tự trên.
- Mỗi nhánh chạy theo cấu hình thử trong 168 bước, từ 18:30 đến 08:30 hôm sau, gồm lần sưởi sáng bình thường. Từ 08:30 đến 10:30, các nhánh dùng lại Hot Loop cho các lệnh thiết bị và cùng yêu cầu bồn 350 K. Chỉ lấy kết quả nếu bồn cuối mọi nhánh nằm trong ±0,01 K so với mục tiêu. Phần chuẩn hóa nhiệt bồn cuối là điều kiện đo của thí nghiệm.
- Điểm dùng reward chính thức với cả ba phần tiện nghi, năng lượng và carbon, lấy trung bình 192 bước. Số kWh gas và chi phí gas trong từng đoạn chỉ dùng để giải thích điểm. Chúng đã nằm trong thành phần năng lượng và carbon. Nếu mọi lệnh của một nhánh trùng từng byte với nhánh đã chạy trong cả 192 bước thì dùng cùng quỹ đạo đó.

## Kết quả

Starter kit `1fb75606` dùng cân bằng năng lượng bồn trong cả hai ca, cùng lịch người với seed 41001. Hai nhánh đối chứng khớp qua 12 bước trong từng ca. Tất cả cấu hình có cùng chuỗi số người trong 192 bước và đạt 350 K ở cuối lượt. Mỗi ca có 11 cấu hình, tương ứng bốn quỹ đạo lệnh khác nhau. [Số liệu từng lượt](results.csv)

| Thay đổi | Δ điểm Fairbanks | Δ điểm Denver | Δ điểm trung bình |
| --- | ---: | ---: | ---: |
| Chỉ bỏ tăng tuần hoàn nước trên Hot Loop | −0.00001120 | +0.00000029 | −0.00000545 |
| Chỉ bỏ dự trữ 348–350 K và điều phối bồn trên Hot Loop | −0.00001020 | −0.00000021 | −0.00000521 |
| Bỏ cả hai cơ chế, dùng Smooth | −0.00001020 | −0.00000021 | −0.00000521 |
| Smooth + rút giữ bồn còn 2 giờ + tắt giữ nhiệt sau hết hạn | −0.00001266 | −0.00000231 | **−0.00000748** |
| ColdTank đầy đủ, thêm hạ mức sàn từ 320 xuống 310 K | −0.00001266 | −0.00000231 | **−0.00000748** |

Mọi Δ trong bảng lấy Hot Loop gốc của cùng ca làm mốc. Điểm Hot Loop là 0.01589704 ở Fairbanks và 0.00443659 ở Denver. ColdTank thành 0.01588439 và 0.00443427. Trung bình giảm từ 0.01016681 xuống 0.01015933, tương đương **0,074%**.

Trên Smooth, mỗi thay đổi riêng của ba tham số tạo cùng lệnh với Smooth. Rút thời gian giữ và tắt chế độ giữ nhiệt sau hết hạn chỉ có tác dụng khi kết hợp. Cặp này hạ thêm 0.00000245 ở Fairbanks và 0.00000211 ở Denver so với Smooth. Mức sàn 310 K tạo cùng lệnh trong cả bốn cặp đối chiếu có và không có thay đổi này.

### Gas khi hâm lại

| ColdTank trừ Smooth | Qua đêm (kWh) | Sưởi sáng (kWh) | Nạp cuối (kWh) | Cả lượt (kWh) | Chi phí gas cả lượt (USD) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fairbanks | −3,946 | −0,065 | +3,887 | −0,123 | −0,00303 |
| Denver | −3,699 | −0,060 | +3,652 | −0,107 | −0,00305 |

Gas ở đoạn nạp cuối bao gồm cả đun bồn và cấp nhiệt cho các phòng. So trực tiếp với Hot Loop, ColdTank dùng thêm 0,07 kWh gas ở Fairbanks và bớt 0,22 kWh ở Denver khi tính cả ba đoạn. Ở Fairbanks, ColdTank cao điểm hơn Hot Loop 0.00001141 nếu chỉ tính 14 giờ đầu. Sau khi đưa cả hai bồn về 350 K, thứ tự đảo chiều và ColdTank thấp điểm hơn 0.00001266.

Hai cửa sổ qua đêm đủ để nhận ra tương tác giữa các tham số và ảnh hưởng của nhiệt còn trong bồn lúc kết thúc. Mức cải thiện quan sát được nhỏ. Điểm ở đây là điểm local của phép thử có giai đoạn nạp chuẩn hóa hai giờ. Đánh giá độ bền cần thêm đêm, tòa nhà và chu kỳ nhiều ngày.

Chạy lại từ thư mục gốc repo với môi trường simulator.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& '../.venv-r2/Scripts/python.exe' -X utf8 -m research.occupancy.ablate_cold_tank --case building_train_8/fairbanks_8
& '../.venv-r2/Scripts/python.exe' -X utf8 -m research.occupancy.ablate_cold_tank --case building_train_4/denver_2
& '../.venv-r2/Scripts/python.exe' -X utf8 -m research.occupancy.ablate_cold_tank
```
