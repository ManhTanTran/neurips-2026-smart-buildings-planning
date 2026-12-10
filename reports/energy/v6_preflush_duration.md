# Giới hạn thời lượng preflush trên v6 Rule

Chat 1 kiểm cơ hội cắt lệnh và thu nhãn ngắn trừ đủ để Chat 2 đánh giá trần cố định. Đối chứng là v6 Rule Version 2, submission #59612289, điểm Kaggle hiển thị 0,00941. Thiết kế được khóa tại commit `0f4f36c` trước khi chạy. [Phiếu thử nghiệm](../../docs/experiments/v6-preflush-duration.md) · [Manifest](../../experiments/energy/v6-preflush-duration/manifest.json).

## Replay lệnh và điện quạt

Notebook được kiểm SHA-256 `e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b`. Biên bản tải lại Kaggle ghi các cell khớp phiên bản 2. Trên từng ca, lớp notebook và biến thể bỏ trần khớp byte với toàn bộ 780 lệnh đã lưu. Phát lại 336 bước từ reset đến 06:00 khớp quan sát trước lệnh và điện quạt trong trace. Công suất từng AHU được cộng và đối chiếu với trường float32 của reward. [Biên bản cell Kaggle](../../experiments/energy/preflush-coil/manifest.json) · [Bằng chứng audit](../../experiments/energy/v6-preflush-duration/audit-status.json).

Giới hạn 31 bước/AHU lấy từ 75% của cửa sổ danh định 42 bước và làm tròn xuống. Bước đã chạy được đếm riêng từng AHU, giữ qua các lần ngắt do chốt. Một lần cắt hợp lệ trong audit cần lệnh RUN 1→0 khi v6 có điện quạt > 1 W và lưu lượng > 10⁻⁶ m³/s. Cột điện phần đuôi đo điện của v6 ở các bước AHU đã quá 31 lượt. Hiệu quả điện thực được đo ở cặp vòng kín.

| Ca | Tòa | Khí hậu | Phút preflush có tải trên ít nhất một AHU | Bước cắt RUN có tải | Lượt AHU cắt RUN có tải | Điện quạt phần đuôi v6, kWh |
|---|---:|---|---:|---:|---:|---:|
| p01 | 8 | Denver | 160 | 0 | 0 | 0 |
| p03 | 7 | Phoenix | 135 | 0 | 0 | 0 |
| p05 · chẩn đoán | 1 | Atlanta | 155 | 0 | 0 | 0 |
| p06 | 4 | Phoenix | 180 | 5 | 24 | 1,734721 |
| p07 | 8 | Denver | 95 | 0 | 0 | 0 |
| p09 | 7 | Phoenix | 155 | 0 | 0 | 0 |
| p11 | 1 | Atlanta | 170 | 3 | 12 | 0,959224 |
| p12 | 4 | Atlanta | 180 | 5 | 30 | 2,213594 |

Tòa 1 và 4 qua điều kiện mở vòng kín. Tổng cộng cắt 66 lượt AHU trong 13 bước tính theo buổi, với 4,907539 kWh điện quạt trên phần đuôi v6. Số liệu từng AHU và từng lệnh có trong bảng audit. p05 được ghi riêng và p10 giữ từ báo cáo chẩn đoán cũ. [Bảng theo buổi](../../experiments/energy/v6-preflush-duration/audit-mornings.csv) · [Bảng theo AHU](../../experiments/energy/v6-preflush-duration/audit-ahu.csv) · [Bảng từng bước](../../experiments/energy/v6-preflush-duration/audit-events.csv).

## Cặp vòng kín

Mỗi nhánh phát lại từ reset cùng seed và cùng trạng thái simulator. So hash bộ nhớ policy và trạng thái vật lý trước quyết định, rồi tại lệnh cắt đầu tiên. Kiểm tiền tố đến lần cắt theo byte, cùng lịch người theo phòng và thời tiết trên cả cửa sổ. Nhánh đủ được so lại với notebook ở mỗi bước. Ở 06:00, công tắc đã hết hiệu lực trên nhánh ngắn. Trần dùng được online từ cấu hình và số lượt đã phát trên từng AHU. Bộ đặc trưng của Chat 2 chỉ dùng dữ liệu có trước lần bật đầu.

Nhãn Δ là tổng điểm ngắn − đủ từ lần bật đầu đến hồi phục chung. Cặp kiểm duyệt giữ điểm đến hạn ở cột riêng. Gần hòa khi |Δ| ≤ 0,005. Vi phạm tiện nghi khi phạt tiện nghi có trọng số trung bình mỗi bước có người tăng quá 10⁻⁷. [Giao thức và tái lập](../../experiments/energy/v6-preflush-duration/README.md).

Có 5 buổi train trên 4 tòa (1, 4, 7, 8). 3 cặp đổi lệnh hồi phục trong hạn, 0 cặp kiểm duyệt và 2 ca không đổi lệnh. Trong các cặp đã hồi phục có 0 ca ngắn có lợi, 0 ca ngắn có hại và 3 ca gần hòa.

| Ca | Tòa | Khí hậu | Bước đổi trước 06:00 | Bước cắt RUN có tải | Phân loại | Δ điểm nhãn | Δ điểm đến hạn | Δ tiện nghi mỗi bước có người |
|---|---:|---|---:|---:|---|---:|---:|---:|
| d01 | 8 | Denver | 11 | 5 | Gần hòa | +0,004650 | +0,004697 | -0,000000738 |
| d02 | 7 | Phoenix | 2 | 2 | Gần hòa | +0,000723 | +0,000844 | -0,000000133 |
| d03 | 4 | Atlanta | 0 | 0 | v6 không bật | — | +0,000000 | +0,000000000 |
| d04 | 7 | Phoenix | 7 | 1 | Gần hòa | +0,000490 | +0,000660 | +0,000000745 |
| d05 | 1 | Atlanta | 0 | 0 | Không đổi lệnh | — | +0,000000 | +0,000000000 |

| Ca | Hết cửa sổ chung, giờ simulator | Δ quạt trước 06:00, kWh | Δ quạt cả cửa sổ, kWh | Δ lạnh, kWh | Δ gas, kWh | Δ carbon, kg | Δ điểm đoạn hồi phục |
|---|---|---:|---:|---:|---:|---:|---:|
| d01 | 2023-08-24 06:00:00 | -1,0616 | -1,0519 | +1,5270 | +0,0000 | +0,0531 | +0,000003 |
| d02 | 2023-04-27 06:00:00 | -0,1640 | -0,1206 | +0,2202 | +0,0000 | +0,0116 | +0,000005 |
| d03 | 2023-07-18 19:00:00 | +0,0000 | +0,0000 | +0,0000 | +0,0000 | +0,0000 | +0,000000 |
| d04 | 2023-05-16 06:00:00 | -0,2628 | -0,2346 | +0,2771 | +0,0000 | +0,0064 | +0,000008 |
| d05 | 2023-03-30 19:00:00 | +0,0000 | +0,0000 | +0,0000 | +0,0000 | +0,0000 | +0,000000 |

Ca vượt chốt tiện nghi **d04**. Ca kiểm duyệt **0**. Ca không đổi lệnh **d03, d05**. Số buổi trùng **0**. Bảng JSON giữ Δ độ-giờ có người, chênh nhiệt cuối, điểm và năng lượng từng nhánh. [Bảng cặp](../../experiments/energy/v6-preflush-duration/pairs.csv) · [Kết quả từng nhánh](../../experiments/energy/v6-preflush-duration/pairs.json) · [Bảng từng AHU](../../experiments/energy/v6-preflush-duration/pairs-ahu.csv).

Ba cặp hữu hiệu đều giảm điện quạt và tăng điện lạnh cơ khí trên cửa sổ chung. Tổng cộng Δ quạt −1,4071 kWh, Δ lạnh +2,0243 kWh và Δ điểm +0,005863 trên ba cặp. Riêng d04 vượt chốt tiện nghi. Mẫu train này chưa ủng hộ dùng trần cố định làm mặc định hoặc mở mô hình chọn thời lượng.

## Bàn giao Chat 2

Dùng một dòng mỗi buổi để so chính sách chạy đủ với áp trần 31 bước. Giữ kết quả tới hạn của ca kiểm duyệt trong phân tích độ nhạy và dùng 0 cho ca có quỹ đạo lệnh giống nhau khi tính tác động triển khai. Chia và ước lượng bất định theo tòa. Hai tòa 2 và 5 chưa được chạy trong Chat 1. Tập này là pilot chọn ngày theo thời tiết đã quan sát, với một seed dùng chung cho hai nhánh. [Trace và checksum](../../experiments/energy/v6-preflush-duration/trace-index.json) · [Danh sách SHA-256](../../experiments/energy/v6-preflush-duration/artifacts.sha256).
