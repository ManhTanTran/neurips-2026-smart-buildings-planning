# Ba thí nghiệm ML trên v4 ngoài Ridge

Đề xuất ngày 09/12/2026. Mốc cục bộ là v4 với điểm dev 0,00921402. CMA-ES lượt hai giảm 1,008% trên train nhưng chỉ giảm 0,195% trên dev. Phạt tiện nghi tăng bằng 78,71% phần tiết kiệm. Nên dùng số đo tiện nghi ngay khi chọn cấu hình trên train. Báo cáo CMA-ES (ngoài kho, `experiments/hvac/release-main/reports/energy/cma2_v4.md`)

## 1. Học khi nào nên đổi lệnh áp suất AHU

V4 kế thừa bộ điều phối chọn theo chi phí tức thời. Ca Phoenix cho thấy tăng áp suất khi van đã mở hết có thể cải thiện tiện nghi. Giả thuyết cần thử là sau khi chốt Phoenix đã hoạt động, vẫn còn tình huống mà thêm hoặc bớt một nấc áp suất tạo lợi ích trong 30 phút kế tiếp. [Mã điều phối](../../hvac/policies/v1_modular/dispatch.py) · [Ca Phoenix](phoenix_comfort.md)

Trên tòa train, chọn các thời điểm theo mức mở van, khoảng cách tới biên tiện nghi và chế độ sưởi/lạnh. Với cùng tiền sử, chạy ba nhánh gồm v4, tăng một nấc và giảm một nấc áp suất ở một AHU đang chạy. Tính lại van và coil theo điểm vận hành tương ứng, giữ các chốt của v4. Sau lần can thiệp, mỗi nhánh chạy v4 trên chính quan sát mới của nó. Dùng cùng seed trong cặp, kiểm tra lệnh và quan sát khớp tới điểm rẽ. Nếu simulator thiếu snapshot đáng tin cậy, phát lại cùng tiền sử. Ghi chênh lệch tổng điểm toàn tòa và từng thành phần trong 30 phút, kiểm tra ở 60 phút để phát hiện phần chi phí dời về sau.

Trước khi fit, tính mức giảm khi luôn chọn nhánh thắng bằng kết quả tương lai tại từng điểm rẽ. Đây là trần lạc quan trên các điểm đã lấy mẫu. Nhân với tần suất xuất hiện, kiểm tra cửa sổ chồng lấn trước khi quy đổi về toàn ca. Nếu trần nhỏ, dừng trước khi tạo thêm dữ liệu. Nếu đủ dư địa, dùng cây nông học chênh lệch điểm và tiện nghi từ quan sát có sẵn lúc quyết định. So với v4 và một quy tắc ngưỡng đơn giản cùng tập hành động. Giữ lệnh v4 ở vùng ít mẫu hoặc khi các tòa validation cho kết quả trái chiều. Cách quay về policy nền lấy cảm hứng từ SPIBB. Bảo đảm lý thuyết của bài gốc cần các giả thiết riêng về dữ liệu và mô hình. [Laroche và cộng sự, ICML 2019](https://proceedings.mlr.press/v97/laroche19a.html)

## 2. Tối ưu Bayes có ràng buộc tiện nghi

Đây là cách triển khai cụ thể cho hướng chỉnh tham số theo ngữ cảnh đã có trong kế hoạch. Bắt đầu với hai tham số BASE_MARGIN và DISTURBANCE_RATE vì cả hai sát biên ở lượt CMA vừa rồi. Dùng các kết quả cũ làm tham khảo khi đủ thông tin về 14 tham số còn lại. Chạy thử mới với các tham số còn lại cố định ở v4. Fit hai mô hình riêng cho chênh lệch điểm và chênh lệch phạt tiện nghi. Trước tiên thử một cấu hình cố định. Sau đó mới cho cấu hình phụ thuộc nhiệt độ ngoài trời quan sát được nếu kết quả khác nhau có hệ thống giữa chế độ nóng và lạnh. Tối ưu ngoại tuyến trên train, khóa cấu hình khi suy luận.

So với lưới nhỏ trên cùng hai tham số, cùng số lượt simulator và cùng tòa validation. Chỉ giữ phương pháp phức tạp hơn nếu nó chọn được cấu hình tốt hơn với cùng ngân sách. Công trình gốc điều chỉnh controller nhiệt theo ngữ cảnh và có ràng buộc khó chịu tích lũy theo ngày. Thử nghiệm ở đây dùng chênh lệch với v4 và ràng buộc của dự án. [Xu và cộng sự, nghiên cứu tối ưu Bayes có ràng buộc](https://arxiv.org/abs/2310.00758)

## 3. Dự báo nhiều bước để chọn thời điểm tắt AHU cuối ca

V4 tắt ở bước cuối khi đạt điều kiện. Trên train, thử tắt sớm thêm một hoặc hai bước. Dùng mô hình cây dự báo trực tiếp cho từng mốc 5, 10 và 15 phút, với đầu vào gồm lịch sử cảm biến, giờ, lệnh ứng viên và chế độ vận hành. Đầu ra quan trọng là khoảng cách nhỏ nhất tới hai biên tiện nghi của các phòng trong nhóm AHU. Đánh giá cả chi phí phục hồi sau ca. Cách dùng cây cho từng mốc và cập nhật quyết định theo quan sát mới có tiền lệ trong điều khiển dự báo HVAC. [Smarra và cộng sự, Applied Energy 2018](https://doi.org/10.1016/j.apenergy.2018.02.126)

Iteration 2 từng thấy mô hình RC 30 phút thua dự báo giữ nguyên nhiệt độ trên hai fold. Trước khi chạy vòng kín, yêu cầu dự báo thắng mốc giữ nguyên nhiệt độ và dự báo vật lý của v4 tại vùng sát biên trên tòa validation. Đếm riêng số lần mô hình dự báo vẫn trong dải nhưng phòng thực sự vượt biên. Chỉ thử nhánh này nếu đo được chi phí AHU còn đủ lớn ở 2–3 bước cuối ca, tính theo tỷ trọng trên toàn episode. [Kết quả R6](../research_iteration_2/phase_results_at_stop.md) · [Logic cuối ca của v4](../../hvac/policies/v4_last_step/policy.py)

## Cách ra quyết định

Ưu tiên thí nghiệm 1 nếu chi phí tạo cặp ngắn khả thi. Nếu phát lại tiền sử quá tốn thời gian, làm thí nghiệm 2 trước. Tách validation theo tòa. Ghi cả số giờ máy, tần suất lệnh thực sự thay đổi và điểm ba thành phần. Sàng lọc năm ca theo cặp, chọn và khóa một ứng viên rồi chấm 14 cặp dev một lần. Áp dụng mốc nhánh ML hiện tại gồm giảm điểm trung bình ít nhất 0,5%, khoảng bootstrap ghép cặp 95% nằm dưới 0, phạt tiện nghi trung bình không tăng và mỗi khí hậu xấu đi tối đa 1%. Dev đã được dùng nhiều vòng. D5 dành cho ứng viên cuối theo quy tắc của repo. [Quy trình đánh giá v4](../../docs/archive/codex_prompt_ml_v4.md)
