# R3 — Đối chiếu ngân sách lượt mô phỏng

R3 hoàn tất ngày 06/12/2026, giờ Việt Nam. Mỗi lượt chấm trong bảng có horizon 8.640 bước.

| Nhóm | Lượt ứng viên đã xác minh | Lượt ứng viên trong manifest | Lượt Hybrid P5 đã xác minh | Lượt Hybrid P5 trong manifest |
|---|---:|---:|---:|---:|
| D2 | 64 | 64 | 8 | 8 |
| D3 | 60 | 60 | 30 | 30 |
| D4 | 36 | 36 | 18 | 18 |
| Tổng | 160 | 160 | 56 | 56 |

Ba manifest dùng 160 trong trần 168 lượt ứng viên R3. P theo zone chiếm suất ứng viên ở D3/D4 và đóng vai trò đối chứng để đo tác động của tích phân. Hybrid P5 dùng 56 trong trần 168 lượt đối chứng chung của R3–R5. Các lượt bổ sung vẫn nằm trong 54 lượt D4 đã khóa. Nhật ký chạy bổ sung và nhật ký D4 được đối chiếu theo cùng mã lượt để mỗi kết quả chỉ được đếm một lần.

Đã xác minh 216/216 lượt theo ba manifest. Tổng thời gian cộng riêng các lượt hợp lệ là khoảng 146,38 giờ, gồm 44,59 giờ D2, 59,33 giờ D3 và 42,46 giờ D4. Hai lượt D3 bị ngắt khi Windows khởi động lại và một lượt D4 dừng vì RAM dùng thêm khoảng 1,14 giờ có biên nhận lỗi. D2 còn bốn lần bắt đầu cũ thiếu biên nhận kết thúc. Các lần đó chưa rõ thời lượng và các ca tương ứng đều có lượt hợp lệ thay thế.

[Ngân sách đã khóa](../../../configs/research_iteration_2/splits-v2.yaml) · [Chiến lược thí nghiệm](../../../docs/archive/research_iteration_2_experiment_strategy.md) · [Kết quả D4](d4_progress.md)
