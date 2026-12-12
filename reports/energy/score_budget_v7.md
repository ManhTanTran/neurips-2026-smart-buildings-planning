# Ngân sách điểm dev của v7

14 ca × 8.640 bước, seed 71004. Tổng 0.0090353977, bootstrap 95% theo ca [0.00636323, 0.01196848]. Sai số cộng ô 1.09e-12.

Mốc top khoảng 0,0086 do chủ dự án cung cấp. Từ v6 công khai 0,00941, khoảng cách là 0,00081 (8,61% điểm v6). Bảng dưới định lượng phần chi phí có thể tác động trên dev của v7. Muốn quy từng phần chênh trên Kaggle cho một thiết bị hoặc giờ cụ thể cần trace của đội top trên cùng ca.

Mỗi ô dưới đây là đóng góp trên 120.960 bước. Số cặp theo khí hậu khác nhau. Giờ làm lấy theo metadata cả ngày nghỉ. Cuối ca lấy bước cuối khi có người hoặc v4 bật chốt. Trong giờ làm, phạt tiện nghi thuộc các phòng có người. Chi phí thiết bị chung phân bổ theo lưu lượng cấp đo tại từng phòng. Khi tổng gió bằng 0, chia đều chi phí chờ rồi gộp theo có người hay trống. Đây là quy ước kế toán khi thiếu công tơ phòng.

Trần tiện nghi giả định xóa toàn bộ phạt. Trần năng lượng và carbon giả định có thể về sàn thấp nhất từng thành phần đo khi mọi AHU tắt cùng ca. Riêng ban đêm giữ dự phòng cho phần trên sàn trong tối đa 12 bước khởi động liền sau, giới hạn bằng phần có thể tiết kiệm trong đêm đó. Đây là giả định về chi phí phục hồi tăng thêm. Trace một policy chỉ đo được chi phí khởi động thực tế. Các trần mô tả từng ô riêng và không bảo đảm đạt đồng thời.

## Ba ô đóng góp nhiều nhất

- Atlanta · Giờ làm có người · Năng lượng: 0.00146704 (16.24%).
- Atlanta · Giờ làm không người · Năng lượng: 0.00094278 (10.43%).
- Minneapolis · Giờ làm có người · Năng lượng: 0.00085228 (9.43%).

## Ba ô có trần lớn nhất

- Atlanta · Giờ làm có người · Năng lượng: 0.00146704 (16.24%).
- Atlanta · Giờ làm không người · Năng lượng: 0.00094278 (10.43%).
- Minneapolis · Giờ làm có người · Năng lượng: 0.00085228 (9.43%).

Dự phòng phục hồi đã trừ trong trần đêm: 0.00002601 điểm năng lượng và 0.00000700 điểm carbon trên toàn dev.

Trace từng ca nằm ở `experiments/hvac/study/dev/v7/`. Mỗi hàng tương ứng năm phút. `hot_k` và `cold_k` lưu độ lệch từng phòng, lấy số phần tử dương theo hàng để đếm phòng, lấy tổng theo hàng để có K·bước từng phía. `room_people` chứa số người theo phòng, `continuous`, `discrete` và các chỉ số slot ghi lệnh HVAC. Điện và gas dùng W, nhân 300/3.600.000 để đổi kWh.

## Tổng theo thành phần

| Thành phần | Điểm | % tổng dev |
|---|---:|---:|
| Tiện nghi | 0.0002335746 | 2.585% |
| Năng lượng | 0.0064962972 | 71.898% |
| Carbon | 0.0023055259 | 25.517% |

Tổng ba thành phần: 0.0090353977.

## Atlanta (4 ca)

Giá trị trong mỗi cột gồm điểm, % tổng dev, trần điểm và % trần.

| Khung giờ | Tiện nghi | Năng lượng | Carbon |
|---|---:|---:|---:|
| Đêm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00001682 · 0.19% · 0.00000596 · 0.07% | 0.00000413 · 0.05% · 0.00000136 · 0.02% |
| Khởi động sáng | 0.00000001 · 0.00% · 0.00000001 · 0.00% | 0.00015749 · 1.74% · 0.00015749 · 1.74% | 0.00003490 · 0.39% · 0.00003490 · 0.39% |
| Giờ làm có người | 0.00000519 · 0.06% · 0.00000519 · 0.06% | 0.00146704 · 16.24% · 0.00146704 · 16.24% | 0.00034414 · 3.81% · 0.00034414 · 3.81% |
| Giờ làm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00094278 · 10.43% · 0.00094278 · 10.43% | 0.00021480 · 2.38% · 0.00021480 · 2.38% |
| Cuối ca | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% |

## Denver (1 ca)

Giá trị trong mỗi cột gồm điểm, % tổng dev, trần điểm và % trần.

| Khung giờ | Tiện nghi | Năng lượng | Carbon |
|---|---:|---:|---:|
| Đêm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000007 · 0.00% · 0.00000001 · 0.00% | 0.00000018 · 0.00% · 0.00000004 · 0.00% |
| Khởi động sáng | 0.00000229 · 0.03% · 0.00000229 · 0.03% | 0.00011975 · 1.33% · 0.00011975 · 1.33% | 0.00026781 · 2.96% · 0.00026781 · 2.96% |
| Giờ làm có người | 0.00020320 · 2.25% · 0.00020320 · 2.25% | 0.00011684 · 1.29% · 0.00011684 · 1.29% | 0.00024916 · 2.76% · 0.00024916 · 2.76% |
| Giờ làm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00011077 · 1.23% · 0.00011077 · 1.23% | 0.00024017 · 2.66% · 0.00024017 · 2.66% |
| Cuối ca | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% |

## Fairbanks (2 ca)

Giá trị trong mỗi cột gồm điểm, % tổng dev, trần điểm và % trần.

| Khung giờ | Tiện nghi | Năng lượng | Carbon |
|---|---:|---:|---:|
| Đêm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000354 · 0.04% · 0.00000266 · 0.03% | 0.00000088 · 0.01% · 0.00000063 · 0.01% |
| Khởi động sáng | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000438 · 0.05% · 0.00000438 · 0.05% | 0.00000484 · 0.05% · 0.00000484 · 0.05% |
| Giờ làm có người | 0.00000014 · 0.00% · 0.00000014 · 0.00% | 0.00021569 · 2.39% · 0.00021569 · 2.39% | 0.00005125 · 0.57% · 0.00005125 · 0.57% |
| Giờ làm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00006855 · 0.76% · 0.00006855 · 0.76% | 0.00001630 · 0.18% · 0.00001630 · 0.18% |
| Cuối ca | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% |

## Minneapolis (4 ca)

Giá trị trong mỗi cột gồm điểm, % tổng dev, trần điểm và % trần.

| Khung giờ | Tiện nghi | Năng lượng | Carbon |
|---|---:|---:|---:|
| Đêm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00002497 · 0.28% · 0.00001563 · 0.17% | 0.00000558 · 0.06% · 0.00000318 · 0.04% |
| Khởi động sáng | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00005266 · 0.58% · 0.00005266 · 0.58% | 0.00005460 · 0.60% · 0.00005460 · 0.60% |
| Giờ làm có người | 0.00000110 · 0.01% · 0.00000110 · 0.01% | 0.00085228 · 9.43% · 0.00085228 · 9.43% | 0.00022905 · 2.54% · 0.00022905 · 2.54% |
| Giờ làm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00051370 · 5.69% · 0.00051370 · 5.69% | 0.00014845 · 1.64% · 0.00014845 · 1.64% |
| Cuối ca | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% |

## Phoenix (2 ca)

Giá trị trong mỗi cột gồm điểm, % tổng dev, trần điểm và % trần.

| Khung giờ | Tiện nghi | Năng lượng | Carbon |
|---|---:|---:|---:|
| Đêm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000944 · 0.10% · 0.00000460 · 0.05% | 0.00000212 · 0.02% · 0.00000077 · 0.01% |
| Khởi động sáng | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00002518 · 0.28% · 0.00002518 · 0.28% | 0.00000845 · 0.09% · 0.00000845 · 0.09% |
| Giờ làm có người | 0.00001552 · 0.17% · 0.00001552 · 0.17% | 0.00039593 · 4.38% · 0.00039593 · 4.38% | 0.00009654 · 1.07% · 0.00009654 · 1.07% |
| Giờ làm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00035311 · 3.91% · 0.00035311 · 3.91% | 0.00008482 · 0.94% · 0.00008482 · 0.94% |
| Cuối ca | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% |

## Singapore (1 ca)

Giá trị trong mỗi cột gồm điểm, % tổng dev, trần điểm và % trần.

| Khung giờ | Tiện nghi | Năng lượng | Carbon |
|---|---:|---:|---:|
| Đêm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000005 · 0.00% · 0.00000001 · 0.00% | 0.00000013 · 0.00% · 0.00000004 · 0.00% |
| Khởi động sáng | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00004988 · 0.55% · 0.00004988 · 0.55% | 0.00001118 · 0.12% · 0.00001118 · 0.12% |
| Giờ làm có người | 0.00000613 · 0.07% · 0.00000613 · 0.07% | 0.00071992 · 7.97% · 0.00071992 · 7.97% | 0.00017250 · 1.91% · 0.00017250 · 1.91% |
| Giờ làm không người | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00027547 · 3.05% · 0.00027547 · 3.05% | 0.00006355 · 0.70% · 0.00006355 · 0.70% |
| Cuối ca | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% | 0.00000000 · 0.00% · 0.00000000 · 0.00% |

## Chẩn đoán tiện nghi

Ô lớn nhất ở Denver, Giờ làm có người. Phía nóng 0.00%, lạnh 100.00%. Ba phòng đứng đầu chiếm 52.27% trong 40 phòng: building_0610/VAV_25 (30.2%), building_0610/VAV_3 (11.2%), building_0610/VAV_34 (10.9%).

68.29% phạt trùng với damper (nóng) hoặc van reheat (lạnh) mở ≥99,5%, hoặc áp suất AHU ≥1.990 Pa. Phần còn lại còn dư trên cả hai lệnh. Phân bổ theo hàm năng suất gốc, có trọng số người và chuẩn hóa theo bước. Bão hòa lệnh là dấu hiệu giới hạn điều khiển. Dữ liệu quan sát chưa tách được sai số dự báo, độ trễ và thiếu công suất vật lý.

Phần lớn phạt đi kèm bão hòa lệnh, nên kiểm tra giới hạn cấp nhiệt hoặc gió trước khi thử Ridge.
Ba phòng chiếm đa số phạt của ô này.

## Thứ tự thử nghiệm

| Hướng | Trần điểm | % tổng dev | Bootstrap 95% theo ca | Quyết định | Giả định |
|---|---:|---:|---|---|---|
| CMA-ES lượt 3, 7–10 ngày | 0.00382358 | 42.318% | 36.448% đến 48.020% | đáng thử | Xóa phần trên sàn của thiết bị trong khởi động và phần phân bổ cho phòng trống trong giờ làm. Ràng buộc giữ tiện nghi, ít tham số. Trần phụ thuộc phạm vi cửa sổ giả định. |
| Ridge sửa dự báo | 0.00006569 | 0.727% | 0.005% đến 2.105% | chưa ưu tiên | Xóa mọi phạt tiện nghi ở phòng còn dư lệnh, giữ nguyên điểm thiết bị. |
| Học nấc áp suất AHU | 0.00003834 | 0.424% | 0.320% đến 0.526% | chưa ưu tiên | Giữ lưu lượng thực từng phòng, mở damper tới tối đa, chọn áp suất liên tục thấp nhất từ 200 Pa. Với Q ∝ damper·√P, P cần = max(200, 2000·max(Q/Qđm)²). Quạt tiêu thụ ∝ Q·P. Quy đổi số W giảm theo tỷ trọng điện trong chi phí và carbon của bước. |

![Đóng góp theo khung giờ và thành phần](score_budget_v7.png)
