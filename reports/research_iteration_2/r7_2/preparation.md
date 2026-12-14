# R7.2 — Actor residual dùng chung tham số

Actor có một bộ trọng số dùng chung cho các VAV, một bộ cho các AHU và một đầu HWS. Mỗi AHU gộp trung bình feature của zone mà nó phục vụ. Critic gộp trung bình theo loại thiết bị. Mapping observation và action lấy từ metadata, không dùng ID thiết bị hoặc tòa nhà làm feature.

Đầu ra khởi tạo bằng 0. Sau huấn luyện, hàm tanh giới hạn residual trong ±0,10 trên thang action chuẩn hóa, rồi wrapper áp bounds của simulator. Action rời rạc tiếp tục do controller nền quyết định.

Bốn test của actor đạt, dùng quan sát và action đã ghi trên topology thật 30 zone/3 AHU và 85 zone/9 AHU. Test kiểm zero init, hoán vị entity/slot, hoán vị observation cùng metadata, bounds và lưu/tải checkpoint. Bốn test wrapper cũng vẫn đạt.

Mô hình có 1.640 tham số (6.560 byte float32). Đo 200 lần trên mỗi topology cho thấy median 0,53 ms và 1,29 ms cho encode + inference cục bộ. Chưa kết luận về runtime cả notebook.

Gate hai lượt zero-residual đủ 8.640 bước trên controller nền đã khóa đạt PASS. Sau khi runner kiểm tra lại wrapper, actor và PPO với 12 test đạt, pilot bắt đầu huấn luyện trên D2 với ba seed. [Kết quả zero residual](../r7_1/results.json)

- [Mã actor](../../../research/rl/residual_policy.py)
- [Kết quả đo latency](profile.json)
