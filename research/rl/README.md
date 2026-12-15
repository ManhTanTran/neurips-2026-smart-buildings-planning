# Điều khiển HVAC bằng Residual PPO

**Một mạng học tăng cường có thể cải thiện lệnh của Hybrid P5 đến mức nào?** Trên hai ca D3, seed 23 giảm điểm trung bình 0,662% so với P5. Seed 11 cũng giảm điểm, còn seed 47 làm điểm tăng ở cả hai ca. Nhóm dừng ở D3 vì mức giảm tốt nhất chưa đạt 5% và kết quả thiếu nhất quán giữa các lần huấn luyện.

[Điểm từng ca (CSV)](../../reports/research_iteration_2/r7_4/d3_scores.csv) · [Điểm Kaggle (CSV)](../../reports/research_iteration_2/r7_4/ppo_public.csv) · [Mã PPO](ppo_numpy.py) · [Cấu hình](../../configs/research_iteration_2/r7-ppo-pilot.yaml) · [Quyết định D3](../../reports/research_iteration_2/r7_4/d3_gate.md)

## Kết quả trên hai ca phát triển

Mỗi bộ điều khiển chạy trên cùng hai ca trong 30 ngày, mỗi bước 5 phút. Mỗi hàng gồm hai lượt đánh giá, mỗi lượt 8.640 bước. Điểm càng thấp càng tốt. Cột cuối so sánh trung bình hai ca với Hybrid P5 trước khi làm tròn.

| Bộ điều khiển | Bước huấn luyện D2 | Denver | Phoenix | Trung bình D3 ↓ | So với P5 |
|:---|---:|---:|---:|---:|---:|
| Hybrid P5, phần bù bằng 0 | — | 0,023339 | 0,055005 | 0,039172 | Mốc |
| P5 + PPO, seed 11 | 33.334 | 0,023300 | 0,054651 | 0,038976 | −0,501% |
| P5 + PPO, seed 23 | 33.333 | 0,023124 | 0,054701 | **0,038913** | **−0,662%** |
| P5 + PPO, seed 47 | 33.333 | 0,023441 | 0,055751 | 0,039596 | +1,081% |

Denver là `building_0721/denver_1` và Phoenix là `building_0615/phoenix_7`. Seed 23 có điểm thấp nhất ở Denver, còn seed 11 có điểm thấp nhất ở Phoenix. Hai ca này chưa đủ để suy rộng kết quả sang các tòa nhà khác. Tất cả số liệu trong bảng đều thuộc D3 nội bộ.

### Vì sao nhóm dừng trước D4?

Theo [tiêu chí đặt trước](../../configs/research_iteration_2/splits-v2.yaml) và [quy tắc chọn mô hình](evaluate_residual.py), seed tốt nhất phải giảm điểm trung bình ít nhất 5%. Cả ba seed đều phải cải thiện điểm trung bình so với P5. Mức tăng cho phép ở phân vị 90 và ca xấu nhất lần lượt là 5% và 10%.

Cả ba seed đều đạt hai điều kiện về phân vị 90 và ca xấu nhất. Mức giảm 0,662% của seed 23 chưa đạt ngưỡng chính, còn seed 47 làm điểm tăng 1,081%. Do đó, nhóm không chọn seed nào để đánh giá trên D4. Với hai ca, phân vị 90 chỉ mô tả cặp quan sát này.

## Kết quả Kaggle sau quyết định dừng ở D3

Sau khi dừng thử nghiệm ở D3, nhóm nộp riêng cả ba seed lên Kaggle. Điểm càng thấp càng tốt. Hai cột chênh lệch dùng Hybrid P5 làm mốc và tính từ năm chữ số thập phân Kaggle hiển thị.

| Bộ điều khiển | Điểm public ↓ | Chênh lệch điểm | Thay đổi so với P5 |
|:---|---:|---:|---:|
| Hybrid P5 | 0.05893 | — | Mốc |
| P5 + PPO, seed 11 | 0.05874 | −0.00019 | −0,322% |
| P5 + PPO, seed 23 | **0.05848** | **−0.00045** | **−0,764%** |
| P5 + PPO, seed 47 | 0.05918 | +0.00025 | +0,424% |
| Trung bình ba seed | 0.05880 | −0.00013 | −0,221% |

**Seed 23 đứng đầu cả hai lần đánh giá**, tiếp theo là seed 11 và seed 47. Hàng cuối là trung bình cộng của ba bài nộp riêng. Trên D3, cả bốn bộ điều khiển đều chạy trên cùng hai ca. Trên Kaggle, tập ca ẩn có thể thay đổi giữa các lần nộp, nên chênh lệch public chưa cho biết riêng phần đóng góp của PPO.

**Nguồn điểm.** [Sổ Kaggle của nhóm](../../docs/experiments/kaggle-results.md) và Kaggle CLI xác nhận Hybrid P5 là bài 59212572, phiên bản 2. Ảnh trang kết quả do nhóm cung cấp ghi cả ba bài Seed 11, Seed 23 và Seed 47 ở phiên bản 1 với trạng thái `Succeeded`. Ảnh không hiển thị mã bài, nên [tệp điểm public](../../reports/research_iteration_2/r7_4/ppo_public.csv) để trống ba ô này.

## PPO thay đổi lệnh nào?

```mermaid
flowchart LR
    O["Quan sát"] --> B["Hybrid P5"]
    O --> E["Đặc trưng theo thiết bị"]
    B -->|"Lệnh nền"| E
    E --> A["Mạng PPO"]
    A -->|"Phần bù ±0,10"| C["Cộng và giới hạn lệnh"]
    B -->|"Lệnh liên tục"| C
    B -->|"Lệnh bật/tắt"| Y["Lệnh cuối"]
    C --> Y
```

Hybrid P5 tạo lệnh nền ở mỗi bước. Mạng PPO học phần hiệu chỉnh nhỏ cho các lệnh liên tục. Lệnh bật hoặc tắt giữ nguyên. [Kiểm tra phần bù bằng 0](../../reports/research_iteration_2/r7_1/results.json) xác nhận lệnh và phần thưởng khớp với P5 trên hai cấu trúc tòa nhà.

| Nhánh mạng | Đầu vào → tầng ẩn → đầu ra | Lệnh được hiệu chỉnh |
|:---|:---:|:---|
| VAV từng vùng | 10 → 16 → 2 | Độ mở cửa gió và van gia nhiệt |
| AHU xử lý không khí | 16 → 16 → 3 | Nhiệt độ gió cấp, áp suất tĩnh và tỷ lệ gió hồi |
| Hệ thống nước nóng | 19 → 16 → 2 | Nhiệt độ nước cấp và chênh áp |

Các thiết bị cùng loại dùng chung trọng số. Khi đánh giá, mạng tính phần bù bằng `0.10 * tanh(logits)` trên thang lệnh chuẩn hóa. Bộ điều khiển cộng phần bù vào lệnh nền rồi giới hạn kết quả theo biên của từng thiết bị.

Nhóm chia **100.000 bước tương tác trên D2** cho ba lần huấn luyện. Mỗi đợt thu thập tối đa 512 bước. Nhóm ước lượng lợi thế bằng GAE với γ = 0,99 và λ = 0,95, sau đó dùng Adam để cập nhật mạng trong 3 lượt với lô 64 mẫu, ngưỡng cắt PPO 0,20 và tốc độ học 0,0003.

## Kiểm tra lại bảng điểm D3

Từ thư mục gốc của nhánh, chạy với Python 3.10 trở lên.

```bash
python research/rl/report_d3.py
```

Lệnh này dùng thư viện chuẩn để đọc [8 lượt D3](../../reports/research_iteration_2/r7_3/d3_results.json), tính lại điểm trung bình, phân vị 90, ca xấu nhất và chênh lệch phần trăm. Chương trình đối chiếu bảng CSV và [quyết định đã lưu](../../reports/research_iteration_2/r7_4/final_gate.json). Kết quả dự kiến là `STOP`. Thêm `--csv` để in bảng số liệu.

Điểm mỗi ca là trị tuyệt đối của tổng phần thưởng chia cho 8.640. Chương trình dùng điểm từng ca đã ghi trong hồ sơ. Muốn chạy lại quá trình huấn luyện cần môi trường và dữ liệu của cuộc thi. Nhóm giữ riêng các trọng số đã huấn luyện và ba notebook nộp thi.

## Đọc mã nguồn

| Tệp | Chức năng |
|:---|:---|
| [residual_policy.py](residual_policy.py) | Mã hóa đặc trưng của từng thiết bị, tính phần bù và giá trị trạng thái |
| [residual_env.py](residual_env.py) | Ghép phần bù vào lệnh P5 và kiểm tra giới hạn |
| [ppo_numpy.py](ppo_numpy.py) | Lấy mẫu Gaussian, tính GAE, hàm mất mát PPO, gradient và cập nhật Adam |
| [train_residual_ppo.py](train_residual_ppo.py) | Chia ngân sách giữa các seed và huấn luyện trên D2 |
| [evaluate_residual.py](evaluate_residual.py) | So sánh từng seed với P5 và quyết định có chuyển sang D4 |
| [report_d3.py](report_d3.py) | Tính lại bảng điểm D3 từ hồ sơ đã lưu |
