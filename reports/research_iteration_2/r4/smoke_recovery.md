# R4 — Xác minh khởi tạo trước sàng lọc D2

R4 dùng Hybrid P5 làm đối chứng. Lần smoke đầu tiên của `offhours_setback` dừng với `IndexError` ở ca Atlanta có ba AHU. NumPy đọc tuple các chỉ số tuần hoàn như chỉ số nhiều chiều của vector lệnh một chiều. Bản sửa chuyển tuple thành danh sách để gán đúng từng vị trí.

- Test hồi quy tái hiện lỗi trên ba vị trí tuần hoàn và xác minh các vị trí khác giữ mức thấp.
- Chạy lại smoke bằng evaluator chính thức. Cả 8/8 lượt, mỗi lượt 12 bước, đều hợp lệ. Riêng `offhours_setback` đã chạy trên hai topology có 3 và 9 AHU.
- Bộ kiểm thử controller, RL và hai suite overlay trong starter kit có 180 test PASS. Hai bản sao suite từ thư mục overlay dùng để phân phối mã, khi được thu thập trực tiếp sẽ tìm inventory sai thư mục.
- Runner bắt đầu D2 sau smoke. Nhóm D2 gồm 8 ca và 4 controller, tổng 32 lượt, mỗi lượt 8.640 bước.

Manifest cũ, bản nguồn trước sửa và log lỗi được lưu cùng nhau. Runner tạo manifest mới cho D2 và smoke sau khi đổi mã. Lượt trước sửa (ngoài kho, `experiments/research-iteration-2/r4/d2-before-recirculation-index-fix/manifest.json`) · Kết quả smoke (ngoài kho, `experiments/research-iteration-2/r4/d2/smoke/results.json`) · Manifest D2 (ngoài kho, `experiments/research-iteration-2/r4/d2/manifest.json`)
