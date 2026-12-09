# Pilot nhiệt độ gió cấp trung gian và dừng làm mát sớm

Ngày 10/12/2026. Đã rà ba nhánh GitHub: main tại c391919, feat/ml-hbd-phase0-7 tại b2598ab và codex/phase4-project-state tại 5f7dbd6. R5 từng thử reset nhiệt độ gió cấp trên Hybrid P5 và ghi nhận 0 bước đổi lệnh. Thử nghiệm áp suất quạt trên v3 thay một đại lượng khác. Chưa tìm thấy phép chấm riêng cho việc thêm các mức nhiệt độ nằm giữa hai nấc của v3. [R5](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/c391919/reports/research_iteration_2/r5/d2_gate.md) · [Phiếu áp suất quạt](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/c391919/docs/experiments/fan-pressure.md)

Quy tắc B đã có chốt theo AHU: nếu một phòng xuống sát mép dưới +0,25 K thì dừng cấp gió ngoài cho nhóm đó. B còn giới hạn lưu lượng bằng cân bằng nhiệt một bước. Pilot mới giữ hai điều kiện này và thêm một dự báo: ngoại suy ba bước từ mức giảm giữa hai lần đọc cảm biến gần nhất, bỏ lệnh làm mát nếu bất kỳ phòng nào trong nhóm sắp chạm mép. Đánh giá lại mỗi 5 phút. Đây là phép thử dừng theo xu hướng, không phải thử lại cùng chốt. [Notebook B dùng làm đối chứng](https://www.kaggle.com/code/tantranmanh/smart-buildings-v6-rule?scriptVersionId=380435058)

## Thiết kế

Trên building_train_8, cùng seed người 72001, 864 bước/lượt (72 giờ). Chạy vòng kín độc lập; xác minh checksum quan sát đầu kỳ và chuỗi tổng người khớp trong từng cặp. Pilot nhiệt độ dùng notebook v3 CMA làm đối chứng ở Atlanta 1, Denver 6 và Phoenix 4. Ứng viên thêm 9 trung điểm vào lưới 10 mức nhiệt độ gió cấp, giữ lưới áp suất/hồi gió và ưu tiên điểm cũ khi chi phí bằng nhau. Pilot dừng sớm dùng notebook v6_rule làm đối chứng ở Denver 6 và Phoenix 4. Hai tệp notebook đều được kiểm SHA-256 trước khi chạy. Điểm trung bình mỗi bước gồm cả ngoài giờ và phục hồi trong cửa sổ pilot.

Đặt notebook B gốc tại `kaggle_submission/v6_rule.ipynb` (SHA-256 được kiểm trong script), rồi chạy từ gốc checkout nghiên cứu:

```powershell
..\.venv-r2\Scripts\python.exe -X utf8 -B -m research.energy.pilot_sat_and_cold_stop
```

Kết quả từng cặp gồm cả ba thành phần điểm, kWh thiết bị và checksum chuỗi action ở `experiments/energy/sat-and-cold-stop/`. Số lần kích hoạt đếm theo quyết định của mỗi AHU ở mỗi bước.

## Kết quả và quyết định

| Hướng | Ca | Đối chứng | Ứng viên | Δ điểm | Số quyết định AHU dùng mức mới hoặc bị chặn |
|---|---|---:|---:|---:|---:|
| Nhiệt độ trung gian | atlanta_1 | 0.00394339 | 0.00394339 | +0.00000% | 0 |
| Nhiệt độ trung gian | denver_6 | 0.00369751 | 0.00369848 | +0.02608% | 233 |
| Nhiệt độ trung gian | phoenix_4 | 0.00836813 | 0.00836812 | -0.00015% | 11 |
| Dừng sớm | denver_6 | 0.00360822 | 0.00362594 | +0.49110% | 72 |
| Dừng sớm | phoenix_4 | 0.00836813 | 0.00836813 | +0.00000% | 0 |

Dừng cả hai biến thể ở pilot. Với nhiệt độ trung gian tại Denver, quạt tăng 0,148 kWh, máy lạnh giảm 0,072 kWh. Với chốt dừng sớm tại Denver, quạt giảm 2,016 kWh và phạt tiện nghi trung bình giảm khoảng 0,00000090, nhưng máy lạnh tăng 3,663 kWh; điểm cao hơn B. Ở Phoenix, B không bật preflush, do đó chốt mới không có dịp tác động. Pilot gồm một tòa, một seed; không có điểm Kaggle cho hai biến thể.

[Số liệu đầy đủ cho năm cặp](sat_and_cold_stop_results.json) · [Mã chạy pilot](../../research/energy/pilot_sat_and_cold_stop.py)
