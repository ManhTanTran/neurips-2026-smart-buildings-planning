# R0.3 — Giao diện và hợp đồng chạy

## Giao diện controller

Khởi tạo `Policy(building_meta_data, action_spec)` mỗi episode và gọi `get_action(obs)` với vector quan sát hiện tại. Thứ tự trường nằm trong `observation_field_names`. Dùng metadata chuẩn hóa để diễn giải nhiệt độ và đơn vị. Tra mapping zone↔AHU và action indices từ metadata ở runtime. Số zone và AHU thay đổi theo tòa nhà.

- Các trường local đã kiểm tra gồm nhiệt độ và setpoint theo zone, thông tin lịch, normalization, mapping zone↔AHU và metadata thiết bị. Policy phải kiểm tra sự hiện diện của trường tùy chọn trước khi dùng. Khi chạy Kaggle, chỉ dùng trường được inference server truyền và cho phép.
- Với K AHU, V zone, action có hai vector `discrete_action` (K+1) và `continuous_action` (3K+2+2V). Dtype, giới hạn và thứ tự lấy từ action spec và mapping. Không suy ra thứ tự từ tên tòa nhà.
- EDA sử dụng log reward/energy/carbon, manifest kịch bản, dữ liệu thời tiết thô và trace actuator để giải thích kết quả. Những artifact này không phải đầu vào policy. Policy dùng quan sát hiện tại và lịch sử của episode theo đúng interface.

**Kết quả R0.3 — PASS cho hợp đồng local.** Hai topology thật đã được kiểm bằng notebook đóng gói và stub Python của constructor Kaggle. Dịch vụ inference Kaggle và runtime 9 giờ cần đánh giá thêm khi có notebook finalist. [Kết quả compile và action đầu tiên](notebook_interface.json)

## Thể lệ ghi nhận ngày 02/12/2026

Kaggle yêu cầu submission qua notebook chạy offline trong tối đa 9 giờ trên CPU hoặc GPU. Dữ liệu ngoài được phép khi miễn phí và công khai. Mỗi kịch bản tính đủ 8.640 bước. Điểm cuối lấy trung bình đều trên 30 kịch bản. [Competition overview](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/overview)

Starter kit dùng Apache-2.0 và giữ NOTICE. Các notebook Hot Loop, Residual PPO, Probe ZT và CPU A/B còn trong danh sách nguồn tham khảo với trạng thái chưa xác minh code/giấy phép. R2.1 sử dụng hồ sơ trong audit, ghi thêm phiên bản và license nếu lấy được. [Audit nguồn tham khảo](../../../docs/archive/research_iteration_2_audit.md#5-notebook-tham-khảo-và-tình-trạng-truy-cập)

## Manifest, kiểm tra và resume

1. Mỗi lượt nghiên cứu cần run ID, task ID, loại `smoke` hoặc `scored`, Git commit của simulator, lockfile SHA-256, Python, split ID và hash, danh sách cặp, policy ID, seed, source/config SHA-256, scorer hash, số bước và worker count. Thay đổi nội dung đã khóa cần run ID mới.
2. Ghi kết quả dưới `experiments/research-iteration-2/<run-id>/`. Mỗi attempt có thư mục riêng và event append-only, gồm trạng thái, thời gian, stderr và đường dẫn artifact. Resume kiểm lại manifest và chỉ bỏ qua lượt đã đạt validation. Ghi trạng thái hoàn tất sau khi kiểm tra artifact và lưu checksum.
3. Dùng `research/controllers/run_hybrid.py::validate_episode` để kiểm summary, đủ dòng timeseries/reward components/AHU log, finite values và tổng reward khớp. Runner phải dùng `evaluate.validate_action` ở runtime và đối chiếu đủ các cặp trong manifest trước khi tính điểm. Chạy smoke được ghi riêng và không vào bảng score.
4. Báo cáo điểm theo cặp, P90/worst và quyết định gate. Dùng UTF-8, câu lệnh và log của project hỗ trợ tiếng Việt. Dùng hai worker mặc định và áp dụng ngân sách trong manifest split.
