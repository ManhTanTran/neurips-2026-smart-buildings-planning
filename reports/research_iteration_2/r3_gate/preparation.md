# R3–R5 — Chuẩn bị gate cho thay đổi cấu trúc controller

Gate nhận điểm của từng cặp đã ghép với controller đối chứng. D2 sàng lọc theo ngưỡng đã khóa, giữ tối đa hai suất chạy sâu cho cả phase. Mỗi ứng viên cần đạt so với incumbent và đối chứng ablation của chính thay đổi đó. Mốc P5 mean của R3.3 có thể làm đối chứng ngay cả khi controller nền R2 khác P5.

Trên D3, ứng viên cần giảm mean ít nhất 5%. D4 xác nhận cùng hướng cải thiện. Tại mỗi nhóm, mức tăng cho phép của P90 là 5% và của ca xấu nhất là 10%. Khi thiếu cặp hoặc hai tập validation không khớp danh sách finalist đã khóa, code dừng thay vì chọn trên phần kết quả còn lại.

Ba test của phần chấm điểm đạt. Chúng xác nhận giới hạn hai suất, từ chối ứng viên thắng incumbent nhưng thua ablation, và giữ incumbent khi D4 có ca xấu nhất vượt ngưỡng. Đây là phép kiểm logic điểm. Các quyết định thực nghiệm còn cần validation action, comfort và thiết bị từ artifact của từng lượt.

[Mã gate](../../../research/controllers/structural_policy_gate.py)

Đã thêm recipe dùng lại cấu hình Hybrid cố định và ghép các lớp thay đổi R3, R4, R5 theo thứ tự. Hai test xác nhận recipe rỗng khớp P5, và recipe ghép giữ được action bounds và reset trạng thái. Recipe này dành cho đường Hybrid. Việc chạy các đối chứng thực nghiệm và chọn policy nền tiếp tục phụ thuộc R2.

[Mã recipe](../../../research/controllers/structural_policy_recipe.py)

Runner structural đã có interface riêng để giữ nguyên checksum của runner R2 đang chạy. Nó đóng băng study cùng hash mã nguồn và kịch bản, từ chối chấm thiếu cặp, kiểm action trước khi gọi simulator và lưu telemetry per attempt. Khi một lượt lỗi, runner dừng xếp thêm công việc. Bốn test runner/recipe đạt trên fixture và dữ liệu manifest local. Chưa chạy smoke simulator với runner mới; đường điều khiển cấu trúc vẫn chờ R2 chốt incumbent.

- [Runner structural](../../../research/controllers/evaluate_structural_iteration2.py)
- [Adapter official evaluator](../../../research/controllers/structural_policy_entrypoint.py)

Pipeline chọn incumbent đã có. R3 sàng lọc 9 ứng viên, R4 sàng lọc 3 và R5 ghi thêm tối đa một phương án ghép từ các thành phần đã qua D2. Mỗi phase chỉ gửi tối đa hai ứng viên vào D3/D4 rồi khóa recipe theo kết quả. Hai test mô phỏng điểm xác nhận giới hạn slot, loại tail xấu và ghép đúng thành phần R5. Đây là logic chạy và chấm; chưa có điểm simulator của R3–R5. Đường triển khai hiện dùng họ Hybrid. Nếu R2 chọn họ khác, cần đối chiếu và mở rộng recipe trước khi chạy.

[Pipeline R3–R5](../../../research/controllers/run_structural_phases.py)

## Đối chứng cho R3.2

Nếu variant PI có chống windup vào D3/D4, variant chỉ có P chiếm một trong hai suất chạy sâu, trừ khi đã nằm trong danh sách chạy. PI phải qua gate trên cùng cặp với cả incumbent và variant P. Nếu danh sách còn một suất trống mà PI cần hai, runner xét ứng viên kế tiếp đủ điều kiện D2. Trần R3 vẫn là 72 lượt ứng viên D2 và tối đa 96 lượt chạy sâu. Lượt incumbent tính vào ngân sách đối chứng riêng.

Kiểm thử ngày 2026-12-02 xác nhận PI có thể qua gate so với incumbent nhưng bị loại nếu không đủ lợi thế so với P ở D3. Tám kiểm thử của gate, runner và lựa chọn R8.2 đạt. Chưa dùng điểm D3/D4 thật cho kết luận R3.2.

## R3.1–R3.2 trên họ PID Water

Đã chuẩn bị biến thể P và PI trên cả PID Water, PI theo zone và PI có setback ngoài giờ. Biến thể chỉ thay hàm điều khiển damper/reheat ở VAV, dùng đúng band và hệ số P của controller nền. PI tách trạng thái sưởi và làm lạnh theo zone, giới hạn phần tích phân theo khoảng actuator còn lại và xóa trạng thái khi reset. Các lệnh AHU, nước nóng và lệnh rời rạc đi qua controller nền.

Đã kiểm tra 3 họ controller qua fixture với action space thật. Trong bộ 11 kiểm thử, các lệnh trung tâm của biến thể P/PI khớp baseline và tất cả action nằm trong biên. Manifest runner ghi thêm mã adapter, PID và PID Water. Runner R3 toàn phase vẫn cần các biến thể R3.3–R3.5 tương ứng nếu R2.6 chọn họ PID. Chưa chạy benchmark R3 trên simulator.

## Tích hợp controller nền do R2.6 chọn

R3 đọc khóa R2.6 và nhận P5, PID Water, PI theo zone hoặc PI có setback làm incumbent. Các thử nghiệm VAV, phối hợp reheat và damper dùng controller nền đã khóa. Tổng hợp nhu cầu R3.3 vẫn thay đổi trên cấu hình P5. Nếu incumbent thuộc họ PID, các biến thể tổng hợp cần qua gate so với cả P5 mean và incumbent. P5 mean dùng suất giải phóng từ STOP capacity-weighted ở D2 và dùng chung trần hai suất khi cần chạy sâu.

Tiền kiểm manifest trên tám ca D2 thật đạt với 9 policy khi incumbent là P5 và 10 policy khi incumbent là PID Water. Chín test gate và runner đạt. Chưa khóa kết quả R2.6 và chưa chấm điểm R3.

## Chạy nối tiếp sau R2.6

Đã đặt tiến trình chờ supervisor R2 hiện tại kết thúc. Sau khi R2.6 có khóa và đủ 48 bản ghi D3 đúng split, `continue_iteration2_rule_studies.py` mới chạy R3, R4 rồi R5 tuần tự, tối đa hai worker. Mỗi lô D2, kể cả lô tổ hợp R5 nếu đủ điều kiện, chạy smoke 12 bước trên hai topology public 30 và 85 zone trước. Smoke có manifest và kết quả xác minh riêng, không dùng làm điểm D2.

Mỗi phase lưu `decision.json` và `benchmark.md` trong thư mục báo cáo. Chuỗi kiểm checksum kết quả, đủ cặp, smoke và gate D3/D4 trước khi chuyển cấu hình sang phase sau. Bộ 39 kiểm thử runner, entrypoint và gate đạt. Tại thời điểm đặt chờ, R2.6 chưa có khóa và R3 chưa chạy. [Mã chạy nối tiếp](../../../research/controllers/continue_iteration2_rule_studies.py)
