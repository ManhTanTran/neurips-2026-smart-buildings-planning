# Dev_14 · Giá trị tăng thêm của B khi ghép với AD

**Đề xuất giữ AD và dừng bổ sung B ở cấu hình này.** Điểm trung bình ADB thấp hơn AD 0,00680%, nhưng chỉ 2/14 ca cải thiện. Bỏ riêng một trong hai tòa có ca thắng đều làm kết luận đảo chiều. Chi phí 06–10h tăng 0,4201%. Không có bằng chứng chắc chắn rằng B giúp giảm điểm trên tòa mới.

## Kết quả ghép cặp

Ngày 14/12/2026, đã đọc đủ 7 ZIP hợp lệ từ bộ kết quả dev14 do chat chính tải. Có 14 ca trên 8 tòa, seed 71004, mỗi lượt 8.640 bước. Chỉ so ADB với AD. Điểm là trị tuyệt đối của trung bình reward toàn lượt, sau đó trung bình đều 14 ca. Δ bằng ADB trừ AD, âm là tốt. Phần trăm chung tính trên điểm trung bình AD.

| Chỉ số | Kết quả |
|---|---:|
| Điểm AD | 0,0089230555 |
| Điểm ADB | 0,0089224491 |
| Δ cả lượt | −0,0000006064 |
| Khoảng bootstrap 95% cho Δ | [−0,000013809, +0,000011060] |
| Trung vị Δ theo ca | +0,0000028484 |
| Thắng / hòa / thua | 2 / 1 / 11 |
| Đổi action_sha | 13/14 |
| Tòa có Δ trung bình âm | 2/8 |
| Giây trung bình AD → ADB | 2.545,6 → 2.556,2 |

Bootstrap lấy lại 8 tòa có hoàn lại 20.000 lần, giữ các ca của mỗi tòa đi cùng nhau và chia cho số ca của mẫu. Khoảng này chứa 0. Chỉ có một seed, các lần chạy dùng chung tài nguyên CPU nên không thể quy toàn bộ chênh thời gian cho B.

## Lợi ích tập trung ở hai ca

- 0610/phoenix_7 đóng góp 56,82% tổng giảm gộp, 0630/singapore_2 đóng góp 43,18%. Hai ca này giảm lần lượt khoảng 626,02 và 419,48 người·K·phút quá nóng. Cả hai đều tăng chi phí năng lượng và carbon, nhưng giảm phạt tiện nghi đủ bù. Cùng dải phoenix_7, tòa 0611 lại tăng điểm.
- Tổng mức giảm của hai ca là 0,000110294, bị 11 ca xấu bù ngược 0,000101804. Loại hai ca thắng thì 12 ca còn lại tăng 0,10466%. Cả tám ca D2 đều xấu đi, kể cả một ca gần như hòa.
- Bỏ toàn tòa 0610, Δ tăng lên +0,0000045151 (+0,05612%). Bỏ toàn tòa 0630, Δ là +0,0000027125 (+0,03146%). Bỏ cả hai tòa, 10 ca còn lại tăng 0,12684%.
- 0700/atlanta_4 tăng nhiều nhất theo điểm tuyệt đối, 0603/atlanta_4 tăng nhiều nhất theo tỷ lệ. Chỉ 0610/denver_1 giữ nguyên SHA hành động và toàn bộ chuỗi chỉ số đã kiểm tra. Trong 13 ca có đổi lệnh, chỉ 2 ca có lợi.

## Chi phí buổi sáng và cả ngày

Mỗi số dưới đây là Δ nhân một triệu. Mỗi khung giờ dùng tổng chi phí trong khung chia cho 8.640 bước, rồi trung bình 14 ca. Các hàng cộng lại thành Δ toàn ngày, sai khác nhỏ do làm tròn.

| Giờ theo trace | Điểm | Năng lượng | Carbon | Tiện nghi |
|---|---:|---:|---:|---:|
| 00–06 | −12,093 | −9,951 | −2,170 | +0,027 |
| 06–10 | +11,988 | +9,396 | +2,123 | +0,469 |
| 10–18 | −2,238 | +7,497 | +1,770 | −11,505 |
| 18–24 | +1,736 | +0,709 | +0,153 | +0,874 |
| Cả ngày | −0,606 | +7,651 | +1,877 | −10,135 |

Khung 06–10h tăng từ 0,0028533433 lên 0,0028653314. Chỉ 5 ca giảm chi phí trong khung này, 8 ca tăng và một ca hòa. Trong 5 ca giảm, chỉ 0610/phoenix_7 thắng cả ngày. 0630/singapore_2 tăng 44,188 đơn vị trong khung này nhưng giảm 91,812 ở các giờ khác. Mức giảm 00–06h toàn tập gần như bị triệt tiêu ngay trong 06–10h. Đóng góp tiện nghi tốt nhất nằm ở 10–18h. Đây là phân rã theo giờ, không thể xác định chi phí trực tiếp của từng lệnh B từ các trace này.

| Ca | Δ cả lượt × 10⁶ | Δ 06–10h × 10⁶ | Δ cả lượt (%) |
|---|---:|---:|---:|
| 0601/atlanta_4 | +20,114 | −15,928 | +0,15248 |
| 0601/minneapolis_4 | +4,754 | −7,209 | +0,06052 |
| 0603/atlanta_4 | +25,560 | +80,751 | +0,29521 |
| 0603/minneapolis_4 | +0,015 | −4,454 | +0,00028 |
| 0610/denver_1 | 0 | 0 | 0 |
| 0610/phoenix_7 | −62,670 | −3,982 | −0,63857 |
| 0611/phoenix_7 | +1,692 | +3,722 | +0,03905 |
| 0630/fairbanks_6 | +6,585 | −7,501 | +0,18093 |
| 0630/singapore_2 | −47,624 | +44,188 | −0,26703 |
| 0631/fairbanks_6 | +0,192 | +0,067 | +0,01426 |
| 0700/atlanta_4 | +31,453 | +42,689 | +0,20204 |
| 0700/minneapolis_4 | +4,005 | +17,356 | +0,04449 |
| 0701/atlanta_4 | +6,320 | +16,449 | +0,10020 |
| 0701/minneapolis_4 | +1,115 | +1,687 | +0,03141 |

## Giới hạn của phép ghép

Trong benchmark.py, AD kế thừa Margin và LeadPolicy, nhận D1 và đặt mode early sau reset. A chỉ có thể mở sớm cửa sổ làm lạnh so với lịch nền cùng trạng thái. D1 điều chỉnh biên khi đang trong giờ tiện nghi, đủ điều kiện và có người theo tín hiệu toàn tòa. package_dev.py đổi phần bù muộn thành late_offset (D1 giữ −0,015 K), đổi self.events và self.minutes của Risk thành risk_events và risk_minutes để tránh đè trạng thái Margin. Đã kiểm tra trực tiếp nội dung gói nhúng.

ADB kế thừa Risk rồi AD và bật enabled. Risk gọi super()._targets trước, nên chỉ chỉnh khi AD đã mở khởi động và chưa vào giờ tiện nghi. Điểm rủi ro chỉ hữu hạn trong 60 phút cuối. Ngưỡng 0,25 K, giảm 20% khoảng còn lại tới cận nóng đã trừ biên nền, tối đa 0,15 K. Khi HbdDispatch cùng trạng thái chọn tắt AHU, B trả lại mục tiêu cũ cho dispatch. Khi bật, các phòng chung AHU vẫn có thể chịu tác động. B không trực tiếp viết lại lịch A hay biên D trong giờ.

Sau thay đổi lệnh, nhiệt độ và lịch sử hồi phục có thể khác. Cả lead_changes và margin_changes đều khác giữa hai nhánh ở 13 ca. Đây là bộ đếm của A và D, không đếm số lần B tác động. action_sha được băm cả lượt, không cho biết bước nào hoặc phòng nào đổi lệnh. Bộ chấm không lưu risk_events, cảnh báo, nhãn từng phòng hay lệnh từng bước. Vì vậy chỉ đo được tác động tổng của thêm B vào AD, chưa tách được chất lượng dự báo, thay đổi AHU và phản hồi về lịch A hoặc biên D. Không suy ra lợi ích public.

## Kiểm tra và tái lập

- [CSV 14 ca](dev14_B.csv) lưu SHA, hai điểm, Δ, phân rã theo giờ và thành phần, tổng chênh lệch nóng/lạnh tính bằng người·K·phút. Các cột pre, am, day, late lần lượt là 00–06, 06–10, 10–18, 18–24. other là ngoài 06–10h. Ngưỡng hòa tuyệt đối 10⁻¹².
- Kiểm tra nội dung 7 notebook cùng SHA gói mã và dữ liệu 2d6d80d9475dcaeb17ea7020144df704b9a9c9e1ac8f2ff2a7ab21d5a8496fdc. Đối chiếu cases.json, mỗi ZIP đúng 12 JSON và 12 NPZ. Đã đọc đủ 84 lượt, kiểm tra seed, bước, dấu điểm, phân rã, độ lệch nhiệt, SHA ban đầu, tổng người và người theo zone giữa sáu nhánh. Các SHA so theo biên nhận vì không có toàn bộ dữ liệu thô để băm lại.
- [Mã phân tích](../../research/energy/v23c_risk/dev14_B.py) và [bốn test giả](../../research/energy/v23c_risk/test_dev14_B.py) dùng Python, NumPy, pandas. Chạy từ gốc worktree với bộ dữ liệu dùng chung ở experiments/v23c/dev14. Mã chỉ ghi CSV trong worktree riêng.

~~~powershell
$env:PYTHONUTF8=1
python -m unittest research.energy.v23c_risk.test_dev14_B
python -m research.energy.v23c_risk.dev14_B
~~~
