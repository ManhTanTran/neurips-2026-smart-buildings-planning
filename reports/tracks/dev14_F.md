# F · Độ tin cậy của xếp hạng dev_14

**Chọn A để xác nhận tiếp.** Trên seed 71004, A giảm 1,3878% điểm so với v23c và đứng nhất cả tám lần bỏ từng tòa. Kết quả ủng hộ A hơn v23c trong mẫu này. Chưa đủ bằng chứng tách chắc A khỏi AD và ADB hoặc dự báo thứ hạng ở seed mới.

## Dữ liệu đã kiểm tra

Đã đối chiếu đủ 7 ZIP, 84 cặp JSON–NPZ và 725.760 bước. Mỗi lượt có 8.640 bước. Điểm là trị tuyệt đối của trung bình reward từng ca, thấp hơn tốt hơn. Cả sáu nhánh của mỗi ca khớp seed, initial_sha, occupancy_sha, zone_sha, chuỗi tổng người và đồng hồ. Đã kiểm tra điểm và thành phần từng lượt từ NPZ, tổng thành phần từng bước, độ lệch nóng/lạnh và nhiệt độ thấp nhất. Không phát hiện sai cặp. Không thực thi notebook hay simulator.

Cả bảy gói nhúng khớp SHA-256 2d6d80d9475dcaeb17ea7020144df704b9a9c9e1ac8f2ff2a7ab21d5a8496fdc, manifest và hash bản đồ. Đọc đúng mã sau đóng gói, bao gồm late_offset riêng của AM và biến trạng thái riêng của Risk. Tên nhánh theo notebook. Lịch của bảy lô khác thứ tự sắp chữ trong cases.json, nên đối chiếu danh sách CASES từng notebook. Có 12 hash lịch theo phòng trên 14 ca. Hai thời tiết của 0610 trùng nhau về chuỗi người, tương tự 0630. Mỗi tòa được giữ nguyên trong một cụm.

## Điểm trung bình đều 14 ca

Δ% = 100 × (điểm nhánh / điểm nền − 1). Các khoảng dưới đây là phân vị 2,5% và 97,5% của bootstrap theo tòa cho từng so sánh, chưa hiệu chỉnh đa so sánh. Hạng 1 là tốt nhất.

| Nhánh | Điểm | Δ% so v23c | Khoảng 95% của Δ% | Tòa tốt hơn / 8 | Đứng nhất bootstrap | Hạng khi bỏ 1 tòa |
|---|---:|---:|---:|---:|---:|---:|
| A | 0,0089151624 | −1,3878 | [−2,1176, −0,4878] | 7 | 82,78% | 1 |
| ADB | 0,0089224491 | −1,3072 | [−2,0118, −0,4488] | 7 | 2,11% | 2–3 |
| AD | 0,0089230555 | −1,3005 | [−1,9997, −0,3660] | 7 | 14,98% | 2–3 |
| D1 | 0,0090346601 | −0,0660 | [−0,0973, −0,0398] | 8 | 0,004% | 4 |
| AM | 0,0090368238 | −0,0421 | [−0,0746, −0,0088] | 7 | 0,12% | 5 |
| v23c | 0,0090406285 | 0 | — | — | 0% | 6 |

A thắng v23c ở 12 ca, hòa 0610/denver_1 và thua 0610/phoenix_7. Mức giảm 125,47 phần triệu điểm gồm tiện nghi 18,47, năng lượng 85,74 và carbon 21,26. Khoảng bootstrap cho Δ điểm là [−206,69, −42,42] phần triệu. D1 có mức giảm nhỏ nhưng cùng dấu trên cả tám tòa.

### Có tách được ba nhánh đầu không?

| Nhánh trừ nền | Δ điểm × 10⁶ | Δ% | Khoảng 95% của Δ% | Tỷ lệ bootstrap nhánh tốt hơn nền |
|---|---:|---:|---:|---:|
| AD trừ A | +7,89 | +0,0885 | [−0,0813, +0,2113] | 15,62% |
| ADB trừ A | +7,29 | +0,0817 | [−0,0195, +0,1817] | 6,26% |
| ADB trừ AD | −0,61 | −0,0068 | [−0,1396, +0,1350] | 51,85% |

Cả ba khoảng đều chứa 0. AD tốt hơn A trên 5/8 tòa nhưng mức thua ở 0610, 0630 và 0700 lớn hơn tổng mức thắng. ADB chỉ hơn AD trên 2/8 tòa. Toàn bộ thứ tự sáu nhánh lặp lại ở 45,59% mẫu bootstrap và 6/8 lần bỏ một tòa. Tần suất đứng đầu không phải xác suất thắng trên dữ liệu mới.

## Ảnh hưởng của từng tòa

Δ từng nhánh so với v23c theo trung bình các thời tiết của tòa, đơn vị phần triệu điểm. Cột cuối là thay đổi của A so với v23c trên các ca còn lại khi bỏ tòa ở dòng đó.

| Tòa | Số ca | A | AD | ADB | D1 | AM | Δ% A khi bỏ tòa |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0601 | 2 | −178,89 | −193,09 | −180,66 | −7,52 | −1,79 | −1,3304 |
| 0603 | 2 | −77,37 | −83,65 | −70,86 | −3,94 | −1,07 | −1,4240 |
| 0610 | 2 | +18,20 | +58,35 | +27,01 | −7,80 | −12,37 | −1,8238 |
| 0611 | 1 | −18,64 | −24,02 | −22,33 | −6,98 | −2,95 | −1,4220 |
| 0630 | 2 | −283,43 | −253,28 | −273,80 | −11,99 | −8,15 | −1,1375 |
| 0631 | 1 | −1,00 | −6,33 | −6,14 | −3,27 | −2,66 | −1,4020 |
| 0700 | 2 | −284,09 | −264,04 | −246,31 | −1,33 | +2,12 | −1,1711 |
| 0701 | 2 | −62,87 | −72,12 | −68,40 | −4,08 | −2,57 | −1,3990 |

- 0630 và 0700 chiếm 64,62% tổng mức giảm ròng của A. Bỏ cả hai, A vẫn dẫn đầu và giảm 0,7818%. Xét đủ 28 cách bỏ hai tòa, A đứng nhất 26 lần. AD vượt A khi bỏ 0610 cùng 0630 hoặc 0700.
- Bỏ lần lượt sáu dải thời tiết, A vẫn dẫn đầu cả sáu lần. Xét riêng D2, AD đứng đầu và A giảm 1,7084% so với v23c. Trong D3, AM đứng đầu, A tăng 0,0545%. Trong D4, A đứng đầu với mức giảm 2,4334%. D3 và D4 chỉ có hai tòa mỗi nhóm.
- Đổi sang mỗi tòa trọng số 1/8, trung bình thời tiết trong tòa trước, giữ nguyên thứ tự. A đạt 0,0081564623 so với v23c 0,0082674722, Δ −1,3427%, khoảng [−2,0627%, −0,4821%], đứng đầu 78,59% mẫu. Bootstrap giữ số tòa D2/D3/D4 lần lượt 4/2/2 và tính đều theo ca cho A đứng nhất 86,33%, Δ trong [−1,9753%, −0,7340%].

## Phương pháp và giới hạn tin cậy

- Mỗi lần rút tám tòa có hoàn lại, giữ cùng số lần xuất hiện cho toàn bộ thời tiết và sáu nhánh của một tòa. Với trung bình đều theo ca, chia tổng điểm theo số ca sau khi rút. Đối chiếu thêm trung bình đều theo tòa. Liệt kê đủ 6.435 vector số lần xuất hiện, tính trọng số đa thức tương ứng 8⁸ = 16.777.216 lượt rút có thứ tự. Không có sai số Monte Carlo. Vẫn chỉ có tám cụm thực tế, một số thời tiết dùng chung giữa các tòa.
- Kiểm tra bổ sung bằng đổi dấu chênh lệch ghép cặp của từng tòa với đủ 256 tổ hợp, hai phía, giả định các cụm độc lập và dấu đối xứng dưới giả thuyết không. Khi tính đều theo ca, A so v23c có p thô 0,0391 và p Holm 0,5469 cho 15 cặp. Không cặp nào qua ngưỡng 5% sau hiệu chỉnh. Khoảng bootstrap mô tả độ nhạy trong mẫu, chưa đủ để công bố thắng chắc sau khi chọn nhánh tốt nhất.
- [T6](v23c_seeds.md) đo biến động điểm tuyệt đối của riêng v23c trên 10 ca × 4 seed × 2.016 bước. SD của trung bình 10 ca khoảng 0,00005137 khi rút seed độc lập và 0,00005119 khi cùng seed. Dev_14 chỉ có seed 71004 và 8.640 bước mỗi ca. Không dùng SD T6 làm sai số của Δ ghép cặp dev, không suy từ 12 lịch sang 12 seed độc lập. Chưa đo tương tác giữa seed và controller trên dev.
- Để phân giải A/AD/ADB, ưu tiên lặp cùng các seed mới cho cả ba và v23c trên cùng 14 ca, giữ cặp trong từng tòa. Theo dõi riêng 0610/phoenix_7 và hai tòa đóng góp lớn. Không suy ra điểm hay thứ hạng private.

## Tái lập

[Mã phân tích](../../research/energy/v23c_seeds/dev14_f.py) và [bốn kiểm thử giả](../../research/energy/v23c_seeds/test_dev14_f.py). CSV UTF-8 gồm [84 biên nhận](dev14_F/audit.csv), [điểm theo tòa](dev14_F/buildings.csv), [xếp hạng](dev14_F/summary.csv), [15 cặp theo hai trọng số](dev14_F/pairs.csv), [bỏ từng tòa](dev14_F/leave_one_out.csv), [độ bền toàn thứ tự](dev14_F/order.csv), [phân tầng](dev14_F/stratified.csv) và [độ nhạy](dev14_F/sensitivity.csv).
