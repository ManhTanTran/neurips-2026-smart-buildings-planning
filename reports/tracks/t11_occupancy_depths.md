# T11 trên nền v6 · So sánh ba mức nới biên nóng

**Khuyến nghị thử tiếp 1,5 K trên seed mới.** Trong tám ca, mức này giảm điểm toàn kỳ 0,2956% so với v6, 0,0653% so với 0,5 K và 0,0637% so với 1 K. Kết quả vẫn đứng đầu khi chốt sớm và khi lần lượt bỏ từng tòa. Phạt tiện nghi tăng nhẹ và hai tòa còn chênh nhiệt độ với v6 lúc kết thúc. Chưa thay đổi cấu hình mặc định của T11.

## Kết quả ngày 13/12/2026

Điểm thấp hơn tốt hơn. Mỗi tỷ lệ được tính bằng tổng điểm chính sách chia tổng điểm đối chứng trên cùng các bước và các tòa, trừ 1 rồi nhân 100. Điểm gộp không phải trung bình các phần trăm từng tòa.

| Chính sách | Điểm trung bình | So với v6 | So với 0,5 K | So với v6 đến 13h thứ Sáu | So với v6 khi bỏ Singapore 4 |
|---|---:|---:|---:|---:|---:|
| v6 | 0,01440787 | — | +0,2310% | — | — |
| T11 0,5 K | 0,01437466 | −0,2305% | — | −0,1115% | −0,1289% |
| T11 1 K | 0,01437444 | −0,2320% | −0,0016% | −0,1915% | −0,2051% |
| **T11 1,5 K** | **0,01436528** | **−0,2956%** | **−0,0653%** | **−0,2521%** | **−0,2588%** |

Mỗi mức T11 thắng v6 ở 7 ca và hòa ở Fairbanks 2, nơi bộ điều khiển không nới. So trực tiếp với 0,5 K, mức 1,5 K thắng 6, hòa 1 và thua 1. So với 1 K, mức 1,5 K thắng 5, hòa 1 và thua 2.

| Tòa | 0,5 K so với v6 | 1 K so với v6 | 1,5 K so với v6 |
|---|---:|---:|---:|
| 1027 · Atlanta 6 | −0,2815% | **−0,4281%** | −0,3947% |
| 1025 · Phoenix 5 | −0,1593% | −0,2311% | **−0,3737%** |
| 1005 · Singapore 1 | −0,2423% | −0,3224% | **−0,4836%** |
| 1008 · Fairbanks 2 | 0,0000% | 0,0000% | 0,0000% |
| 1012 · Atlanta 3 | −0,3123% | −1,0770% | **−1,5628%** |
| 1010 · Phoenix 3 | −0,2779% | **−0,3630%** | −0,3326% |
| 1018 · Singapore 4 | **−0,6698%** | −0,3483% | −0,4549% |
| 1014 · Fairbanks 1 | −0,0609% | −0,0795% | **−0,0909%** |

**Vì sao 1 K gần hòa 0,5 K?** Trước 13h thứ Sáu, 1 K giảm thêm 0,0801% so với 0,5 K. Sau mốc này, mức 0,5 K tiết kiệm nhiều điểm hơn, chủ yếu ở Singapore 4. Tính cả sáu ngày, 1 K chỉ còn tốt hơn 0,0016%. Nếu lần lượt bỏ từng ca, 1 K có thể xếp sau 0,5 K. Trong cùng phép kiểm tra, 1,5 K luôn đứng đầu, tốt hơn 0,5 K từ 0,0232% tới 0,1301%. Đây là phân tích độ nhạy trên cùng tám ca.

## Tiện nghi và hồi phục

| So với v6 | 0,5 K | 1 K | 1,5 K |
|---|---:|---:|---:|
| Lượt nới nhầm phòng còn người / tổng lượt phòng | 0 / 7.714 | 0 / 7.334 | 0 / 7.630 |
| Điểm năng lượng và carbon tiết kiệm mỗi bước × 10⁶ | 32,966 | 33,373 | 42,684 |
| Δ phạt tiện nghi mỗi bước × 10⁶ | −0,237 | −0,054 | +0,094 |
| Phần lợi ích sau 13h thứ Sáu | 55,2% | 23,6% | 21,0% |
| Chênh nhiệt độ tối đa lúc 13h thứ Sáu | 0,045 K | 0,046 K | 0,046 K |
| Số ca chênh hơn 0,1 K lúc 06h thứ Bảy | 3 | 3 | 2 |
| Chênh nhiệt độ tối đa lúc 06h thứ Bảy | 1,033 K | 0,676 K | 0,688 K |

Ở 1,5 K, điểm năng lượng cộng carbon giảm 0,2987% so với v6. Phạt tiện nghi tăng 0,0808% so với phạt tiện nghi v6, tương ứng 0,22% phần điểm tiết kiệm từ năng lượng và carbon. Mức phạt tăng nhiều nhất ở Singapore 4. Bộ điều khiển tính lại lệnh cho các phòng cùng cụm xử lý không khí, nên vẫn cần theo dõi tiện nghi kể cả khi mọi phòng được nới đều trống.

| Giai đoạn | Tổng chênh điểm 0,5 K | Tổng chênh điểm 1 K | Tổng chênh điểm 1,5 K |
|---|---:|---:|---:|
| Trước can thiệp | 0 | 0 | 0 |
| Bốn buổi chiều 13h–19h | −0,388142 | −0,897648 | −1,279890 |
| Bốn đêm 19h–02h30 | −0,000020 | −0,000027 | −0,000027 |
| Bốn buổi sáng 02h30–13h | +0,182542 | +0,544413 | +0,814869 |
| Từ 13h thứ Sáu đến 06h thứ Bảy | −0,253382 | −0,108828 | −0,123718 |

Nới 1,5 K tiết kiệm nhiều điểm nhất buổi chiều. Chi phí sáng hôm sau làm mất khoảng 64% phần tiết kiệm đó. Dù vậy 1,5 K vẫn tiết kiệm nhiều nhất khi cộng đủ các giai đoạn. Tới 06h thứ Bảy, Phoenix 5 có 9 phòng lệch hơn 0,1 K so với v6, lớn nhất 0,640 K. Singapore 4 có 22 phòng, lớn nhất 0,688 K. Cả hai tòa đều trống ở bước cuối. Các giá trị trên đo chênh lệch với v6, không phải mức vượt ngưỡng tiện nghi.

**Bước tiếp theo** nên khóa trước 1,5 K và v6, chạy thêm seed độc lập và kéo dài qua lần có người tiếp theo để kiểm tra chi phí hồi phục. Tám ca và một seed chưa đủ để suy ra kết quả bảng xếp hạng.

## Giao thức và tệp đối chiếu

Các notebook Kaggle CPU riêng tư đều đã hoàn tất phiên bản 1. [v6 và T11 0,5 K](https://www.kaggle.com/code/tantranmanh/t11-occupancy-v6-ab/versions/1) · [T11 1 K](https://www.kaggle.com/code/tantranmanh/t11-occupancy-v6-1k/versions/1) · [T11 1,5 K](https://www.kaggle.com/code/tantranmanh/t11-occupancy-v6-1p5k/versions/1).

- Hai notebook mới chỉ thay `EXTRA_K` trong bộ điều khiển. Cùng tám tòa T6, seed 74111 và 1.728 bước 5 phút từ 06h Chủ nhật đến 06h thứ Bảy. Chỉ nới phía nóng ở phòng suy đoán trống từ 13h đến trước 19h thứ Hai–thứ Năm, khi tòa còn ít nhất 5 người quan sát được và thỏa điều kiện cấp lạnh.
- Dùng lại tám biên nhận v6 của phiên 0,5 K sau khi xác minh SHA-256. Chạy 16 lượt T11 mới trên Kaggle. Tổng cộng 32 lượt khác nhau cho bốn cấu hình. Chỉ phân tích dữ liệu đã lưu và kiểm thử mã trên máy.
- Đã so từng byte của tám biên nhận v6 giữa ba phiên. Từng cặp khớp quan sát đầu, số người từng phòng, lệnh và điểm trước lần nới đầu. Điểm tính lại từ checkpoint khớp JSON và hai CSV của từng phiên. Cả ba mức đạt tiêu chí sàng lọc ban đầu. Không nộp bài lên bảng xếp hạng.
- Trong gói kết quả, mở `so_sanh.html` để chọn tòa và mốc kết thúc. Bốn bảng gồm `tong_hop.csv`, `so_sanh_cap.csv`, `theo_ca.csv` và `theo_giai_doan.csv`. Mỗi thư mục `0p5k`, `1k`, `1p5k` có notebook, JSON, hai CSV và checkpoint.
- Trong worktree, dùng `python -X utf8 -m tools.compare_t11_depths "đường-dẫn-thư-mục-kết-quả"` để kiểm tra và xuất lại các bảng. Dùng `python -X utf8 -m tools.build_t11_depths` để tạo lại hai notebook từ bản 0,5 K. Khi nhập notebook vào Kaggle, dùng CPU và bật Internet để cài thư viện. Nếu không có đầu vào checkpoint hợp lệ, notebook sẽ tự chạy cả hai nhánh trên Kaggle.

| Mức | SHA-256 checkpoint |
|---|---|
| 0,5 K | `29a41c3d659e76d17ca58b6c8372d4c8a6f7130e71cb31367cea46bfb73d7d43` |
| 1 K | `da4d913ec493a6db921c8013ad2253a1b55ff2f0ef189c73ddcbbae8943a3c39` |
| 1,5 K | `c0a3a41fffcae5befeddbedbe4200a5c7b55466ba1359d50bdd5910f8900653a` |
