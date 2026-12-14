# Prompt cho Codex · Sửa sai số dự báo nhiệt độ trên v4

Làm việc trong repo `neurips-2026-smart-buildings-planning` trên Windows. Đọc `AGENTS.md`, `docs/score_improvement_plan.md`, `hvac/policies/v1_modular/observer.py`, `hvac/policies/v1_modular/policy.py`, `hvac/policies/v4_last_step/` và công cụ chấm theo phiên bản. Viết báo cáo, nội dung cell Markdown và thông báo `print` bằng tiếng Việt UTF-8. Dùng API nội bộ của repo khi phù hợp.

## Mục tiêu và đối chứng

Dùng `v4` làm đối chứng cố định. Điểm dev của v4 là 0,00921402. Thử Ridge dùng chung giữa các phòng để ước lượng phần sai số dự báo nhiệt độ một bước của v4. Giữ nguyên biên tiện nghi, tham số CMA-ES và logic chọn lệnh của v4 trong phép thử đầu tiên. Mọi quyết định suy luận dựa trên metadata được cấp, quan sát hiện tại và lịch sử của kịch bản đang chạy.

## Quy trình

1. **Kiểm tra căn thời gian.** Ghi dự báo gốc, nhiệt độ quan sát và lịch sử lệnh của v4. Dùng trace nhỏ để chứng minh dự báo nào ứng với quan sát nào. Đích Ridge là nhiệt độ quan sát trừ giá trị dự báo gốc tại đúng mốc. Mỗi hàng đầu vào chỉ dùng giá trị đã có ở thời điểm phát dự báo. Thử nghiệm tương đương từng byte khi hiệu chỉnh bằng 0.
2. **Thử ngoại tuyến.** Bắt đầu với dữ liệu v4 hợp lệ đã lưu. Nếu thiếu trường, tạo trace trên một pilot nhỏ. Dùng đặc trưng từ nhiệt độ phòng và ngoài trời, lệnh HVAC đã áp dụng, phần dư đã quan sát và metadata phòng có sẵn. Chia train và validation theo tòa. Giữ các tòa dev và D5 ngoài tập fit và chọn siêu tham số. So ba nhánh gồm v4 gốc, hiệu chỉnh trung bình động và Ridge. Báo MAE tổng, P90 sai số tuyệt đối và sai số có dấu ở nhóm gần hai mép dải. Chốt cửa sổ, trọng số và giới hạn hiệu chỉnh từ tập train và validation.
3. **Sàng lọc vòng kín.** Nếu Ridge thắng cả hai đối chứng ngoại tuyến ở vùng gần mép dải, thêm hiệu chỉnh vào đúng điểm tạo dự báo cho điều khiển. Dùng mức hiệu chỉnh giới hạn từ validation và quay về v4 khi đầu vào thiếu hoặc ngoài miền đã định. Chạy năm kịch bản screen theo cặp, cùng seed và số bước. Báo điểm, tiện nghi, năng lượng, carbon, tần suất kích hoạt và thời gian chạy. Dừng nếu điểm trung bình tăng hoặc phạt tiện nghi tăng trên screen.
4. **Xác nhận một ứng viên.** Khóa mã và trọng số sau screen bằng SHA-256. Chấm một lần trên 14 cặp dev của v4, tận dụng kết quả v4 đã lưu khi provenance khớp. Đề xuất đóng gói nếu điểm giảm ít nhất 0,5%, bootstrap ghép cặp 95% nằm hoàn toàn dưới 0 và trung bình từng khí hậu xấu đi tối đa 1%. Giữ chốt tiện nghi bằng cách yêu cầu phạt tiện nghi trung bình không tăng so với v4. Ghi sáu khí hậu, ca xấu nhất và phương pháp bootstrap. Xem 14 cặp là tập phát triển đã dùng nhiều lần. Giữ D5 theo quy tắc đánh giá cuối của repo.

## Bàn giao

Ghi giả thuyết, manifest, cấu hình, ngân sách thực tế và quyết định vào `reports/energy/`. Ghi nhánh đạt hoặc bị loại vào nguồn lịch sử phiên bản và sinh lại `docs/VERSIONS.md` bằng công cụ có sẵn. Nếu đạt, đăng ký phiên bản theo số còn trống, đóng gói notebook dùng NumPy với trọng số cố định và kiểm tra chuỗi lệnh khớp notebook. Dừng ở bản đóng gói cục bộ. Giữ nguyên các bản đã khóa, tệp thí nghiệm và commit đang có. Việc nộp Kaggle hoặc push cần yêu cầu riêng từ chủ dự án.
