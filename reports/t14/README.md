# T14 · Khi nào nên thay đổi giờ khởi động HVAC?

**Giữ [v23c](../../docs/FLOW.md) làm đối chứng. Chưa triển khai Contextual Bandit hay RL tuần tự cho một biến thời gian chung toàn tòa.** Chọn lịch theo trạng thái giúp giảm 0,2763% điểm mô phỏng tuần hai, thấp hơn mục tiêu 2%. Lợi ích tập trung ở Phoenix. Khi bỏ Phoenix, chi phí tăng 0,0090%.

**Kaggle · T14.1 Early15 đạt 0,00936**, bằng điểm public hiển thị của v23c. [Phiên bản 1](https://www.kaggle.com/code/nv101010/t14-1-v23c-early15) đã được chấm xong ngày 14/12/2026, mã bài 59849789. T14.2 chỉ có kết quả mô phỏng trong báo cáo này.

## Ý tưởng và ba lần kiểm chứng

v23c cập nhật ước lượng nhiệt từng phòng và tự điều chỉnh giờ khởi động. T14 đặt câu hỏi liệu có thể cải thiện thêm bằng một hiệu chỉnh nhỏ, trong khi giữ nguyên cách phân bổ lệnh HVAC. Bước đầu đo tác động của từng lựa chọn trước khi đầu tư huấn luyện một tác nhân RL.

| Giai đoạn | Can thiệp | Kết quả mô phỏng |
|---|---|---|
| T14 · [Biên tiện nghi](margin.csv) | Tăng hoặc giảm riêng biên sưởi hoặc làm mát 0,10 K trong giờ hoạt động | Cả bốn cấu hình đều tăng chi phí. Mức tăng thấp nhất là 0,0130% |
| T14.1 · [Giờ khởi động cố định](lead.csv) | Lùi 15 phút hoặc sớm 15, 30 phút mỗi ngày | Lùi 15 phút giảm điểm 0,0274% nhưng phạt tiện nghi tăng 7,84%. Sớm 15 phút giảm điểm 0,0214% và giảm phạt tiện nghi 8,67% |
| T14.2 · [Giờ khởi động theo trạng thái](week2.csv) | Học từ kết quả của năm lịch trên cùng trạng thái lúc 03h | Tuần hai giảm điểm từ **0,01371998** xuống **0,01368207** |

T14 và T14.1 dùng cùng tuần đầu, điểm nền 0,01619262. T14.2 đánh giá trên tuần kế tiếp ở ba tòa cũ. Không so trực tiếp điểm tuyệt đối giữa hai tuần. Các tỷ lệ cải thiện dùng 100 × (1 − điểm trung bình ứng viên / điểm trung bình gốc). Điểm thấp hơn tốt hơn.

## T14.2 · Tách tác động của một quyết định

Trong T14.1, mỗi lịch chạy suốt tuần nên nhiệt độ và bộ nhớ điều khiển lúc 03h có thể đã khác nhau. T14.2 sao chép cả mô phỏng lẫn bộ điều khiển từ quỹ đạo gốc trước mỗi quyết định.

```mermaid
flowchart TD
    A["v23c lúc 03h · cùng trạng thái và nguồn ngẫu nhiên"] --> B["Muộn 15 phút"]
    A --> C["Giữ nguyên"]
    A --> D["Sớm 15 phút"]
    A --> E["Sớm 30 phút"]
    A --> F["Sớm 60 phút"]
    B & C & D & E & F --> G["06h · trở lại v23c trên từng nhánh"]
    G --> H["Đo chi phí 24 giờ đầu và 24 giờ kế tiếp"]
    H --> I["Tuần 1 · ước lượng lợi ích từng lịch"]
    I --> J["Tuần 2 · chạy liên tục với trạng thái do chính sách tạo ra"]
```

- Ba cặp tòa và thời tiết gồm 1010/Phoenix, 1012/Atlanta, 1015/Minneapolis. Mỗi cặp có hai seed lịch người 73001 và 73002, hai tuần và năm ngày làm việc mỗi tuần. Tổng cộng 60 trạng thái và [300 kết quả](paired.csv).
- Cộng độ dịch sau hệ số thích nghi, trước giới hạn 30 đến 179,69 phút. Giữ nguyên biên nhiệt và các lệnh điều khiển khác của v23c. Chỉ thay lịch của sáng đang xét. Tính cả chi phí trước 06h.
- Đối chiếu số người từng phòng trên mọi nhánh. Phát lại nhánh 0 đầu mỗi tuần cho từng cặp tòa–seed. Cả 12 lượt khớp lệnh, quan sát và số đo trong 576 bước. Sáu quỹ đạo tuần đầu khớp lệnh và điểm thành phần của T14.1.

### Cách học và kiểm tra

Từ 30 trạng thái tuần đầu, hồi quy lợi ích của từng lịch trên năm trạng thái gần nhất. Đầu vào gồm độ thiếu và thừa nhiệt lớn nhất và trung bình, nhiệt độ ngoài trời, hệ số thời gian của v23c, cờ thứ Hai và ước lượng nhiễu. Trọng số là 1 / (0,25 + bình phương khoảng cách đã chuẩn hóa). Giữ lịch gốc khi lợi ích dự báo không vượt 0,1% chi phí ngày. Không đưa lịch người tương lai, mã tòa hoặc seed vào quyết định.

Trong tuần hai, mỗi quyết định dùng trạng thái thực tích lũy từ các quyết định trước. Mô hình đã có nhãn cho mọi lựa chọn ở từng trạng thái tuần đầu. Phương pháp này là hồi quy có giám sát. Thí nghiệm chưa huấn luyện Bandit, PPO hay SAC.

| Tòa | Seed 73001 | Seed 73002 | Diễn giải |
|---|---:|---:|---|
| Phoenix | +1,1565% | +1,1384% | Hai seed cùng được lợi từ khởi động sớm |
| Atlanta | −0,0270% | −0,1006% | Chi phí tăng ở cả hai seed |
| Minneapolis | 0% | 0% | Cả năm lựa chọn đều bắt đầu trước 175 phút do chạm trần và bước 5 phút |

Hai seed chia sẻ thời tiết và hình học. Kết quả chỉ kiểm tra dịch chuyển thời gian trên ba tòa đã dùng để học. Chưa kiểm tra tòa mới.

### Vì sao cần xem thêm ngày tiếp theo?

| Lựa chọn từng sáng | 24 giờ đầu | 24 giờ sau | Tổng tác động 48 giờ |
|---|---:|---:|---:|
| Muộn 15 phút | +0,3572 | −0,4027 | −0,0456 |
| Sớm 15 phút | −0,1139 | +0,1414 | +0,0275 |
| Sớm 30 phút | −0,1687 | +0,1949 | +0,0262 |
| Sớm 60 phút | −0,3897 | +0,5063 | +0,1167 |
| Chọn sau khi biết chi phí 24 giờ | +0,7958 | −0,3405 | +0,4553 |
| Chọn sau khi biết chi phí 48 giờ | +0,5977 | −0,0210 | +0,5767 |

Mỗi ô là tổng chi phí tiết kiệm được của các can thiệp riêng lẻ chia cho [tổng chi phí gốc hai tuần](baseline.csv), nhân 100. Số dương biểu thị tiết kiệm. Các cửa sổ 48 giờ chồng nhau, nên bảng này chỉ giúp phân tích tác động. Hai dòng cuối dùng thông tin tương lai và không thể coi là điểm của một lịch chạy liên tục hay giới hạn tối đa của RL.

Ví dụ, lùi giờ khởi động giúp tiết kiệm trong ngày đầu nhưng phát sinh chi phí lớn hơn vào ngày sau khi cộng trên toàn tập. Trong 128 nhánh có chênh lệch 24 giờ vượt 0,000001 về trị tuyệt đối, 63 nhánh có tác động ngày sau lớn hơn 10% mức thay đổi ngày đầu và 5 nhánh đảo dấu khi tính đủ 48 giờ.

## Quyết định nghiên cứu

**Contextual Bandit.** Với đủ nhãn từ simulator, có thể so trực tiếp các lựa chọn bằng hồi quy. Trước khi thử khám phá trực tuyến, cần chứng minh lợi ích lặp lại ngoài Phoenix và vượt lịch cố định trên cùng tuần đánh giá.

**RL tuần tự.** Hiệu ứng qua ngày đáng đo nhưng chưa cho thấy PPO sẽ thắng. Ở Minneapolis, nhiều hành động trùng nhau sau khi áp giới hạn. Ưu tiên đo phân phối nhiệt giữa các phòng khi đã chạm trần, sau đó đánh giá trên tòa và tuần mới. Tách riêng thay đổi giới hạn khỏi thay đổi phương pháp học.

[Goldfeder và cộng sự, ICCVW 2025, Hình 3–4](https://openaccess.thecvf.com/content/ICCV2025W/SEA/papers/Goldfeder_Evaluating_Performance_of_Reinforcement_Learning_Agents_to_Control_Buildings_Efficiently_ICCVW_2025_paper.pdf) so sánh tác nhân RL và lịch trích xuất trên cùng một tòa qua các tháng. T14 dùng lịch cố định làm đối chứng và kiểm tra phần lợi ích của việc chọn theo trạng thái.

## Kiểm tra số liệu

Chạy `python reports/t14/verify.py` từ thư mục gốc với Python, pandas và NumPy. Script đọc năm CSV trong thư mục này, kiểm tra đủ cặp và tính lại các bảng. Không cần chạy simulator.

- [margin.csv](margin.csv) và [lead.csv](lead.csv) chứa chi phí trung bình mỗi bước của tuần đầu. [week2.csv](week2.csv) so sánh gốc và chính sách chạy liên tục. Cột actions liệt kê độ dịch yêu cầu từ thứ Hai đến thứ Sáu, dương là sớm hơn.
- Trong [paired.csv](paired.csv), weekday bằng 0 cho thứ Hai. arm là độ dịch yêu cầu tính bằng phút, start_min là thời gian bắt đầu thực tế trước 06h. score và next_cost là tổng chi phí trong hai cửa sổ kế tiếp. Các cột delta tính ứng viên trừ gốc, nên số âm là tiết kiệm. [baseline.csv](baseline.csv) chứa mẫu số theo tuần, tòa và seed.
