# Ramp sưởi sớm cho Hot Loop

Notebook residual PPO, mục 4c và mục 5, thử ramp tăng mục tiêu sưởi 1 K mỗi giờ trước khi có người. Hot Loop Nov14 đã có ramp sưởi riêng. Thử nghiệm này dùng một quy tắc cố định bổ sung tối đa 0,6 K vào biên sưởi của những phòng chưa theo kịp đường mục tiêu 1 K/giờ trước giờ làm. Ứng viên dựa trên nhiệt độ hiện tại mà Hot Loop đã hiệu chỉnh độ trễ và cờ tiện nghi trong quan sát. Notebook residual PPO (ngoài kho, `Tham_khao/yes-rl-can-run-a-building-residual-ppo.ipynb`)

## Thiết kế

- Đối chứng là `SaturatedHotLoopPolicy` từ cell 2 của notebook Hot Loop Nov14. Mã thử nghiệm kiểm tra SHA-256 của cell gốc trước khi chạy. Notebook Hot Loop (ngoài kho, `Tham_khao/smart-buildings-hot-loop-full-nov14.ipynb`)
- Chạy 864 bước, tương đương 72 giờ mỗi lượt, trên bốn tòa nhà ở Fairbanks, Denver, Phoenix và Singapore. Mỗi lượt dùng một tiến trình riêng. Hai lượt trong một cặp có cùng cấu hình, seed 1701, quan sát đầu và chuỗi số người.
- Điểm mỗi kịch bản là trị tuyệt đối của reward trung bình mỗi bước. Báo cáo lấy trung bình các kịch bản với trọng số bằng nhau và lưu từng thành phần tiện nghi, năng lượng và carbon.
- Điều kiện thử thêm hai tòa nhà trong 7 ngày là giảm điểm trung bình ít nhất 0,00001, thắng ít nhất hai trong bốn kịch bản và không làm kịch bản nào tăng quá 0,00010.
- Mốc Kaggle 0.01001 đến từ lần nộp Hot Loop gốc. Các kịch bản local công khai dùng để so sánh ghép cặp.

## Kết quả 72 giờ

| Kịch bản | Hot Loop gốc | Ramp sưởi sớm | Chênh lệch | Số bước bù mục tiêu |
|---|---:|---:|---:|---:|
| `building_train_1/fairbanks_1` | 0.01936155 | 0.01955267 | +0.00019112 | 36 |
| `building_train_4/denver_2` | 0.00449118 | 0.00448731 | −0.00000387 | 36 |
| `building_train_8/phoenix_4` | 0.00870907 | 0.00870907 | 0 | 1 |
| `building_train_2/singapore_1` | 0.00408819 | 0.00408819 | 0 | 0 |
| **Trung bình** | **0.00916250** | **0.00920931** | **+0.00004681** | |

Điểm tăng 0,51%. Tại Fairbanks, phần phạt tiện nghi giảm 0,00007829, nhưng phần phạt năng lượng và carbon tăng tổng cộng 0,00026941. Denver cũng có đánh đổi tương tự và chỉ giảm điểm rất nhẹ. Bước bù ở Phoenix tạo cùng hành động với đối chứng. [Số liệu chi tiết](pilot_72h.csv)

Ứng viên thắng một trong bốn kịch bản và vượt mức tăng tối đa cho phép ở Fairbanks. Kết quả dừng ở vòng sàng lọc 72 giờ. Hot Loop gốc có điểm local thấp hơn trong phép so sánh này.

Chạy lại từ thư mục gốc repo bằng Python của môi trường simulator.

```powershell
& '../.venv-r2/Scripts/python.exe' -X utf8 research/controllers/evaluate_hot_loop_warmup_ramp.py --stage pilot_72h --workers 2
```
