# R8.3 — Chuẩn bị notebook từ quyết định D5

Evaluator và notebook dùng chung `iteration2_policy_factory.py`. Trình đóng gói đọc kết quả D5 và khóa finalist, đối chiếu đủ ca và tính lại gate từ reward từng episode. Recipe phải đúng với policy được chọn. Mỗi source và checkpoint đều phải khớp SHA của manifest D5. Notebook nhúng recipe, LICENSE và NOTICE. Nếu có PPO, checkpoint được đổi đường dẫn sang tệp tương đối trong notebook và giữ nguyên SHA.

Đã thực thi cả ba code cell offline với bốn recipe thử: PID Water, P5, PID kết hợp reset nước nóng, và residual có checkpoint tạo riêng cho kiểm thử. Mọi source và checkpoint nhúng đều đúng SHA, import lấy từ bản nhúng, action qua kiểm tra shape và bounds, stub nhận đúng class và đường dẫn dữ liệu. Bộ 34 kiểm thử runner, recipe và gate liên quan đạt. Các recipe thử không phải kết luận D5.

Chưa có notebook chính thức R8.3. Trình đóng gói yêu cầu quyết định D5 thật. Còn cần kiểm định notebook cuối trên trace đại diện và so ngân sách runtime 9 giờ trước khi đưa cho người dùng nộp Kaggle.

## Kiểm định offline và ước tính runtime

Bản notebook thử P5 khớp cả 17.280 action đã lưu trên hai trace P6 gồm 30 và 85 zone, với kết nối mạng bị chặn trong bước replay. Thời gian inference riêng trên máy này là 29,90 và 68,33 giây cho 8.640 bước. Đây là diễn tập trên P5, không phải xác nhận controller cuối. [Bằng chứng diễn tập](p5_rehearsal.json)

Đã đặt bước đóng gói và kiểm định chờ D5. Khi có decision, validator chạy lại hai trace ở hai môi trường Python độc lập để so SHA toàn bộ action của source repo và notebook. Ước tính runtime tuần tự dùng tổng thời gian D5 của controller được chọn, cộng 10% và 30 lượt inference theo topology chậm nhất đã replay. Chỉ đưa notebook vào thư mục nộp nếu ước tính không vượt 9 giờ. Kết quả Kaggle vẫn chờ người dùng nộp thủ công.
