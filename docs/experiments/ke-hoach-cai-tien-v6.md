# Kế hoạch cải tiến v6 Rule và prompt mở chat

Đối chứng là **v6 Rule Version 2, bài #59612289, Kaggle 0.00941**. Câu hỏi kế tiếp là liệu v6 có thể giữ lợi ích làm mát trước giờ với ít phút chạy quạt hơn. Trong 6 buổi train hồi phục theo hạn gốc, bật đều tốt hơn tắt. Phép so đó chưa đo một buổi bật ngắn. [Kết quả 12 cặp bật/tắt](../../reports/energy/world_model_preflush.md)

| Chat | Khi mở | Bàn giao để quyết định |
|---|---|---|
| Nhiệt độ gió cấp trung gian | Đã có chat riêng; tiếp tục tại đó | Replay Denver có 43 bước đổi lệnh khi đang làm lạnh. Chờ kết quả vòng kín, tiện nghi và hồi phục. |
| 1 · Kiểm tra thời lượng preflush trên trace | Mở ngay, có thể chạy song song với chat nhiệt độ gió cấp | Số buổi, số tòa có lệnh thực đổi; một trần thời lượng có thể tính online; manifest cho pilot hoặc lý do dừng. |
| 2 · Pilot giới hạn thời lượng | Sau khi chat 1 khóa ứng viên và tìm thấy lệnh thực đổi trên nhiều hơn một tòa train | Điểm, điện quạt, điện lạnh, gas, tiện nghi và nhiệt cuối từng cặp. |
| 3 · Xác nhận trên tòa mới | Chỉ mở nếu pilot giảm tổng điểm sau hồi phục và đạt dung sai tiện nghi | Kết quả so với v6 trên tòa giữ lại, quyết định đóng gói. |

### Chat 1 · Khai thác dữ liệu đã có

> Trong repo neurips-2026-smart-buildings-planning, đọc docs/experiments/ke-hoach-cai-tien-v6.md và báo cáo world_model_preflush.md. Kiểm kê trace v2, nhận diện đúng quỹ đạo v6 qua parity. Trên train, lập bảng mỗi buổi và AHU gồm thời điểm bắt đầu, số bước preflush, số bước quạt thực chạy và điện quạt phần cuối. Phân biệt phút quạt chạy bình thường với phút do preflush. Kiểm tra code v6 xem ngân sách thời gian có biết tại lúc quyết định không. Nếu có, thử một trần 75% ngân sách danh định; nếu không, dùng một trần số bước cố định chọn từ phân bố thời lượng train. Tuyệt đối tránh dùng thời lượng thực cuối buổi làm đầu vào online. Giữ lần bật đầu và các chốt cũ, kiểm tra lệnh sau giới hạn. Báo số bước thực đổi, số buổi và số tòa độc lập; điện phần cuối chỉ là ước lượng cơ hội. Khóa một cấu hình, cách reset theo buổi/AHU và manifest các ca train mới. Dừng nếu chỉ đổi cờ nội bộ hoặc chỉ có tín hiệu ở một tòa. Cập nhật phiếu trên GitHub.

### Chat 2 · Kiểm tra tác động điều khiển

> Đọc kế hoạch cải tiến v6 và phiếu bàn giao của chat 1. Dùng v6 Rule đã nộp làm A; B chỉ thêm trần thời lượng đã khóa. Đối chiếu A với notebook và lệnh khi tắt thay đổi. Chọn trước ca train có can thiệp trên nhiều tòa và một ca đối chứng; khóa seed, trọng số, dung sai tiện nghi, tiêu chí hồi phục và hạn chạy. Ghép cùng trạng thái, lịch người, thời tiết và bộ nhớ policy tới lần đổi lệnh đầu. Sau can thiệp, trả cả hai nhánh về cùng quy tắc. Đo điện quạt tiết kiệm, điện làm lạnh và gas phát sinh trong ca, tổng điểm chính thức qua hồi phục, tiện nghi khi có người và trạng thái nhiệt cuối. Ghi riêng ca chưa hồi phục. Chỉ chuyển tiếp nếu thực sự giảm thời gian chạy quạt, tổng điểm trung bình giảm, giữ tiện nghi và đạt các điều kiện đã khóa. Ghi từng cặp và quyết định lên GitHub, kể cả khi dừng.

### Chat 3 · Kiểm tra khả năng chuyển sang tòa khác

> Đọc phiếu pilot giới hạn thời lượng. Nếu đạt, khóa SHA của policy và tham số trước khi chấm. Dùng tòa public chưa tham gia chọn trần, xem nhãn hay chỉnh quy tắc; báo rõ nếu chỉ còn ca thời tiết mới trên tòa đã thấy. Giữ v6 Rule làm A, lặp lại phép so cùng seed và cửa sổ hồi phục. Báo số tòa, số cặp, tỷ lệ thắng, chênh điểm theo tòa, độ bất định và ca xấu nhất. Kiểm tra riêng tiện nghi và chi phí hồi phục. Nếu qua điều kiện dev của dự án, đóng gói notebook và đối chiếu lệnh với mã đã khóa. Cập nhật sổ thử nghiệm, liên kết báo cáo và đề xuất nộp để chủ dự án quyết định.

**Phạm vi cho cả ba chat.** Dùng quan sát công khai và dữ liệu train; giữ D5 cho đánh giá cuối. p05 và p10 đã được xem nên chỉ dùng chẩn đoán. Giữ nguyên các thay đổi của chat khác, ghi cell/print và báo cáo bằng tiếng Việt. Mỗi chat lấy phiếu, manifest và SHA từ GitHub để tiếp tục. Chỉ thử ghép nhiệt độ gió cấp với thời lượng sau khi từng thay đổi riêng có bằng chứng cải thiện trên v6. World model vẫn thiếu dữ liệu theo tiêu chí đã khóa: 9/24 cặp hồi phục.
