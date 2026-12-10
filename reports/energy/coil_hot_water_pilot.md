# Pilot v3 CMA + nước nóng theo tải coil

## Cấu hình đã khóa

- Đối chứng là `energy-hbd-cma.ipynb` có điểm Kaggle **0.00944**. SHA-256 của notebook là `46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b`. [Notebook đối chứng](../../kaggle_submission/energy-hbd-cma.ipynb)
- Ứng viên giữ chốt áp suất Phoenix và 15 tham số `g04-06` của v3. Công thức 4C từ commit `b2598ab` lấy tải nhiệt đã tính cho từng coil, cột áp tham chiếu 12 bar, phần dự phòng 4 K và độ hụt nhiệt dự kiến của bồn. Khi áp suất ước tính vượt 14 bar, công thức yêu cầu ít nhất nhiệt độ nước hiện tại cộng 4 K trước khi áp dụng giới hạn v3. Cổng chống đóng băng của 4C dùng trung bình mũ OAT theo phòng với hệ số `1/288` và ngưỡng `273,15 K`. Cổng đóng hoặc thiếu quan sát nhiệt độ thì dùng lệnh v3. [Policy 4C gốc](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/b2598ab1393a0c5d476dbaf250dd0c52c183cce0/research/policies/hbd_aligned_policy.py) · [Ứng viên Python](../../hvac/policies/v8_coil_hot_water/policy.py)
- Hai ca train dùng seed `72001` và bước 5 phút. Mỗi nhánh chạy 1.440 bước từ cùng trạng thái ban đầu. 4C được bật trong 864 bước đầu và cả hai nhánh dùng quyết định điểm đặt của v3 trong 576 bước hồi phục, giữ trạng thái đã tích lũy. Manifest được commit trước khi chạy ở `1339a1c` với SHA-256 `10a9e5614a198fe1943821ea3de829a05a7b48175bf8ef7dc13ffac0d0190afe`. [Manifest đã khóa](../../experiments/energy/coil-hot-water/manifest.json)
- Gas lấy từ công suất burner, điện gồm quạt, làm lạnh và bơm. Điểm là chi phí simulator với trọng số tiện nghi 0,6, năng lượng 0,2 và carbon 0,2. Nếu bồn ứng viên lạnh hơn cuối kỳ, tính thêm gas theo `6,27 MJ/K` và định giá năng lượng cùng carbon ở bước cuối theo hàm điểm simulator.

## Kết quả toàn cửa sổ 1.440 bước

| Ca và nhánh | Bước cổng mở / đổi lệnh nước / bơm thực chạy | Nước thực đầu bước, khoảng K | Nước trung bình khi bơm chạy, K | Gas tích lũy, kWh | Điện tích lũy, kWh | Phạt tiện nghi có trọng số, điểm/bước | Điểm có trọng số/bước | Tổng điểm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Atlanta · v3 | — / — / 289 | 331,186–349,967 | 339,386 | 733,577 | 63,910 | 5,574400e-7 | 0,002668902 | 3,843219 |
| Atlanta · v8 | 764 / 352 / 308 | 310,948–340,000 | 313,061 | 725,262 | 65,956 | 5,574161e-7 | 0,002654357 | 3,822274 |
| Phoenix · v3 | — / — / 0 | 328,486–340,000 | — | 0,000 | 1.490,122 | 1,130521e-6 | 0,009643314 | 13,886372 |
| Phoenix · v8 | 864 / 0 / 0 | 328,486–340,000 | — | 0,000 | 1.490,122 | 1,130521e-6 | 0,009643314 | 13,886372 |

Atlanta có 281 bước 4C đổi lệnh dưới tải trong khi cả hai bơm chạy. Trong 280 bước, nước cấp thực sai khác ít nhất 0,10 K, vượt yêu cầu hai bước. Trung bình trên 281 bước đó, nước cấp ứng viên thấp hơn 26,793 K. Gas giảm **8,315 kWh (1,134%)**, điện tăng **2,046 kWh**, phạt tiện nghi đổi **−2,389e-11 điểm/bước**. Điểm Atlanta giảm **0,545%**. Phoenix có cùng chuỗi quan sát và số đo ở hai nhánh, kể cả khi cổng OAT 4C mở.

### Hồi phục và nhiệt tích trữ cuối kỳ

Ở đầu hồi phục Atlanta, bồn v3 ở 337,930 K và bồn v8 ở 310,948 K. Trong 576 bước hồi phục, v3 dùng 14,425 kWh gas và v8 dùng 61,335 kWh. Khoản gas bù trong hồi phục là 46,910 kWh. Tính đủ hồi phục, cả hai bồn kết thúc ở 337,930 K tại Atlanta và 328,478 K tại Phoenix. Chênh nhiệt cuối kỳ bằng 0 K ở cả hai ca, nên gas và điểm sau hiệu chỉnh bằng số đo.

### Điều kiện đạt

Hai ca đều đạt ngưỡng phạt tiện nghi **+1e-9 điểm/bước**. Trung bình ghép cặp giảm từ **0,006156108** xuống **0,006148836 (−0,118%)**. Tổng điểm trên 2.880 bước ghép cặp giảm từ **17,729591** xuống **17,708646**. Ứng viên đạt cả năm nhóm tiêu chí đã khóa và đủ điều kiện nộp Kaggle.

Lượt xác nhận sau khi sửa lỗi xuất JSON tái lập từng mảng của cả bốn trace và cho cùng quyết định. [Số đo, checksum và kết quả từng tiêu chí](../../experiments/energy/coil-hot-water/results.json)

## Đối chiếu khi tắt tính năng

Trên bốn trace vòng kín của hai ca, v3 Python và 4C khi tắt khớp notebook đối chứng từng byte qua tổng cộng 5.760 bước. Khi bật 4C trên cùng quan sát, lệnh chỉ khác tại điểm đặt nước nóng.

Chốt Phoenix có 0 bước kích hoạt trong pilot. Kiểm tra riêng ở điều kiện giả lập có tải làm mát, ngoài trời 301 K và damper mở hết xác nhận v3 và v8 cùng kích hoạt chốt ở bước bão hòa thứ sáu.

## Reset

Reset ứng viên tái lập lệnh từng byte trên cả bốn trace. Trong từng cặp, checksum trạng thái đầu và lịch sử người khớp.

## Giới hạn thiết bị và quan sát

Mọi lệnh qua action spec. Lệnh nước nằm trong 310–350 K, lệnh áp bơm nằm trong 0–20 bar và áp bơm lớn nhất ở ứng viên là 12,338 bar. Khi che tín hiệu nhiệt độ nước hoặc OAT, lệnh trở về v3. Ứng viên dùng quan sát của policy và tải coil do v3 tính, còn số đo vật lý, điểm và năng lượng tích trữ được lấy ở trình chạy pilot.

## Notebook và Kaggle

Notebook **v8**, Kaggle **Version 1**, chạy CPU ngoại tuyến. Notebook khớp từng byte với policy Python qua 1.440 quan sát Atlanta trên tòa 30 phòng, gồm 332 bước đổi lệnh 4C dưới tải. SHA-256 `40decacc6cb385d5162dccf4696797d9f8bf09b485ebde631c6ebae84e74f7a5`. [Notebook v8](../../kaggle_submission/v8_coil_hot_water.ipynb) · [Notebook trên Kaggle](https://www.kaggle.com/code/tantranmanh/smart-buildings-v8-coil-hot-water)

Kaggle tiếp nhận đúng một bài nộp, **#59613608**, lúc 00:51 ngày 10/12/2026 (UTC+7). [Kaggle Version 1 đã nộp](https://www.kaggle.com/code/tantranmanh/smart-buildings-v8-coil-hot-water?scriptVersionId=380447600)

Kaggle đã chấm xong bài **#59613608** với điểm công khai **0.00944**. Chênh lệch so với v3 CMA là **0.00000** ở độ chính xác hiển thị. Giữ v8 làm bản đối chiếu và kết thúc lượt thử với một bài nộp.

## Tái lập

Chạy từ gốc repo với môi trường Python của starter-kit. Thư mục đích phải mới. Mỗi ca ghi hai tệp NPZ chứa chuỗi quan sát, lệnh, công suất và điểm theo bước. [Trình chạy](../../research/energy/run_coil_hot_water_pilot.py)

```powershell
python -X utf8 -m research.energy.run_coil_hot_water_pilot --starter <duong-dan-starter-kit> --output <thu-muc-ket-qua-moi>
```
