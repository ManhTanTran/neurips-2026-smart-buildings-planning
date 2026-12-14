# R3 — Khôi phục D3 ngày 05/12/2026

Windows khởi động lại lúc 02:45 giờ Việt Nam. Ngay trước đó, runner ghi hai lượt dở dang với cùng mã thoát `1073807364`. Cả hai thiếu `summary.json` và `action_telemetry.json`.

| Controller | Ca | Thời gian trước khi ngắt |
|---|---|---:|
| P theo zone | `building_0617/phoenix_7` | 57,1 phút |
| Hybrid P5 | `building_0617/minneapolis_5` | 10,1 phút |

Đã đối chiếu manifest, trạng thái, checksum đầu ra và telemetry của 68/90 lượt đã hoàn thành. Runner khôi phục lúc 02:50 và bắt đầu hai lượt trên từ bước đầu. Lịch khôi phục dùng cùng manifest D3 đã khóa, 8.640 bước mỗi lượt và tối đa hai worker. Log của lần chạy mới hiển thị tiếng Việt bằng UTF-8.

Cả hai lượt chạy lại đã hoàn tất và được kiểm checksum. P theo zone đạt 0,04695 trên Phoenix, còn Hybrid P5 đạt 0,04690 trên Minneapolis. Tiến độ D3 sau khôi phục là 70/90 lượt.

Sự kiện benchmark (ngoài kho, `experiments/research-iteration-2/r3/d3/events.jsonl`) · [Tiến độ đã xác minh](d3_progress.md)
