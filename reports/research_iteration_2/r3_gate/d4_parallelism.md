# R3 — Thử tăng số lượt D4 chạy song song

Máy có 12 lõi vật lý, 20 luồng và 15,8 GiB RAM sử dụng được. Sáng 05/12/2026, hai lượt D4 chính dùng tối đa khoảng 1,6 GiB RAM vật lý mỗi lượt theo số đo đỉnh quan sát được. Số RAM khả dụng dao động khi các công việc khác trên máy cùng chạy.

Lúc 11:44, khi có khoảng 2,6 GiB RAM khả dụng, đã thử chạy thêm Hybrid P5 trên ca `building_0633/singapore_2`. Lượt thử dùng simulator và manifest D4 đã khóa, với đầu ra trong thư mục staging. RAM khả dụng giảm xuống 335 MiB trong một mẫu đo. Đã dừng riêng lượt thử sau khoảng một phút. Hai lượt D4 chính tiếp tục chạy, còn lượt thử chưa được tính vào kết quả D4. Sau khi dừng, máy báo lại khoảng 1,9 GiB RAM khả dụng.

Lúc 12:24, bốn mẫu trước khi tăng số lượt cho thấy RAM khả dụng từ 4.144 đến 4.387 MiB. Sau đó đã khởi chạy lại lượt Hybrid P5 và thêm lượt PI có anti-windup trên `building_0633/singapore_2`, mỗi lượt trong thư mục staging riêng. Hai lượt chính vẫn chạy. Trong năm mẫu khi cả bốn lượt đang chạy, RAM khả dụng từ 2.405 đến 2.920 MiB. Các mẫu cuối ghi 0 lượt đọc trang mỗi giây. Đây là số đo tại thời điểm chạy bốn lượt trên hai topology đang xét.

Đến 12:57, cả hai lượt bổ sung đã hoàn tất đủ 8.640 bước và được đưa vào bảng D4 chính sau khi kiểm checksum kết quả và telemetry. Hybrid P5 đạt 0,06124 trong 31,7 phút, còn PI đạt 0,04390 trong 32,1 phút. D4 đã xác minh 14/54 lượt. Sau hai lượt bổ sung, hai worker chính tiếp tục chạy và máy báo 2.488 MiB RAM khả dụng.

Lúc 13:02, ba mẫu liên tiếp cho thấy 2.553–2.566 MiB RAM khả dụng. Đã khởi chạy thêm P theo zone trên `building_0633/singapore_2` để hoàn tất đối chiếu ba controller trên ca này. Sau khoảng một phút, cả ba tiến trình đều tiến triển và máy báo 1.929 MiB RAM khả dụng. Sự kiện lượt P theo zone (ngoài kho, `experiments/research-iteration-2/r3/d4-additional-worker-3/events.jsonl`)

Lượt P theo zone hoàn tất 8.640 bước sau 27,7 phút. Kết quả đã qua kiểm tra checksum và được đưa vào D4. Cả ba lượt trên ca `building_0633/singapore_2` đều đã xác minh.

Lúc 13:35, đã dùng lượt bổ sung tiếp theo cho Hybrid P5 trên `building_0633/minneapolis_6`. Ba mẫu trước khi chạy cho thấy 2.276–2.281 MiB RAM khả dụng. Sau một phút với ba tiến trình, máy báo 1.828 MiB RAM khả dụng. Sự kiện lượt Minneapolis (ngoài kho, `experiments/research-iteration-2/r3/d4-additional-worker-4/events.jsonl`)

Lượt Minneapolis hoàn tất 8.640 bước sau 24,4 phút, đạt 0,04287 và đã được đưa vào D4 sau khi kiểm checksum. D4 đạt 18/54 lượt. Hai tiến trình chính tiếp tục chạy, với 1.990 MiB RAM khả dụng lúc kiểm tra.

Lúc 14:10, sau khi RAM khả dụng trở lại 2.460–2.518 MiB qua ba mẫu, đã chạy thêm PI có anti-windup trên `building_0633/minneapolis_6`. Sự kiện lượt PI ở Minneapolis (ngoài kho, `experiments/research-iteration-2/r3/d4-additional-worker-5/events.jsonl`)

Lúc 14:19, đã mở hàng đợi bổ sung cho tối đa bốn lượt còn thiếu của `building_0633`. Lần chạy thử chọn Hybrid P5 trên Fairbanks làm lượt đủ điều kiện đầu tiên. Hàng đợi đợi còn hai worker và ba mẫu RAM khả dụng liên tiếp từ 2.400 MiB trở lên trước khi mở thêm một lượt. Nó chỉ chọn case còn cách runner chính ít nhất tám vị trí trong manifest, giữ đầu ra riêng và kiểm checksum trước khi chuyển kết quả. Tại thời điểm mở hàng đợi, ba lượt trước đó vẫn đang chạy.

Lúc 14:35, lượt PI bổ sung trên Minneapolis hoàn tất trong 24,5 phút, đạt 0,02683 và đã qua kiểm checksum. D4 đạt 21/54 lượt. Hai worker chính tiếp tục chạy, còn hàng đợi chờ thêm RAM.

Sau khi RAM khả dụng đạt 2.679 MiB, hàng đợi tự mở lượt Hybrid P5 trên `building_0633/fairbanks_6`. Lúc 15:24, ba mẫu với ba worker cho thấy 3.314–3.394 MiB RAM khả dụng, đủ mở thêm lượt PI trên cùng ca. Lúc 15:25, cả bốn tiến trình đều đang chạy và máy còn 2.557 MiB RAM khả dụng. Nhật ký hàng đợi (ngoài kho, `experiments/research-iteration-2/r3/d4-additional-worker-backfill/events.jsonl`) · Lượt PI Fairbanks (ngoài kho, `experiments/research-iteration-2/r3/d4-additional-worker-6/events.jsonl`)

Lúc 15:35, lượt Hybrid P5 đầu tiên do hàng đợi mở đã hoàn tất trong 24,6 phút, đạt 0,02716. Kết quả đủ 8.640 bước, qua kiểm checksum và đã được đưa vào D4. Đây là lượt xác minh thứ 24.

Lượt PI bổ sung trên cùng ca đã hoàn tất và qua kiểm checksum trước 15:50, đạt 0,01679. D4 đạt 25/54 lượt. Ca Fairbanks này còn lượt P theo zone trong danh sách đã khóa.

Đến 19:57, hàng đợi bổ sung đã kết thúc sau khi xác minh và chuyển đủ ba lượt của nó vào D4. P theo zone đã hoàn tất hai ca Fairbanks và Minneapolis của `building_0633`. Tổng tiến độ D4 là 37/54 lượt với 12/18 ca đủ cả ba controller.

Lúc 19:59, khi ba mẫu ghi 3.559–3.584 MiB RAM khả dụng và không có lượt đọc trang, đã mở thêm Hybrid P5 trên `building_0635/singapore_2`. Đây là một trong các lượt cuối của manifest. Sau khi worker khởi tạo, ba mẫu trong lúc chạy ghi 848–943 MiB RAM khả dụng và 0–3 lượt đọc trang mỗi giây. Ba worker vẫn tiến triển ở thời điểm đo. Lượt bổ sung cuối nhóm Singapore (ngoài kho, `experiments/research-iteration-2/r3/d4-additional-worker-7/events.jsonl`)

Lượt `building_0635/singapore_2` đã hoàn tất đủ 8.640 bước sau 66,6 phút, đạt 0,06693 và qua kiểm checksum. Đến 21:15, D4 đã xác minh 42/54 lượt và hai worker chính đang chạy các lượt của `building_0740`.

Sự kiện lượt bổ sung Hybrid P5 (ngoài kho, `experiments/research-iteration-2/r3/d4-additional-worker/events.jsonl`) · Sự kiện lượt bổ sung PI (ngoài kho, `experiments/research-iteration-2/r3/d4-additional-worker-2/events.jsonl`) · [Tiến độ D4](d4_progress.md)
