# v23c · Tổng kết thử nghiệm A–H

**A cải thiện nhiều nhất trên dev_14.** Làm mát sớm theo tốc độ hạ nhiệt thực tế giảm điểm **1,3878%** so với v23c. D1 giảm **0,0660%** và là phương án duy nhất trong năm ứng viên không vượt ngưỡng tiện nghi nội bộ trên dev_14. Đã nộp riêng A và D1 để kiểm chứng trên Kaggle.

## Điểm thi Kaggle

Mốc [v23c g01-02](../../docs/FLOW.md) có điểm public **0,00936**. Điểm thấp hơn tốt hơn. Cột chênh lệch dùng điểm public hiển thị của Kaggle, có thể bị làm tròn.

<!-- scores:start -->
| Bản | Mã bài nộp | Trạng thái | Điểm public | Δ so với v23c |
|---|---|---|---:|---:|
| [A](https://www.kaggle.com/code/tantranmanh/v23c-a-dev14/versions/1) | 59854779 | COMPLETE | 0,00934 | -0,2137% |
| [D1](https://www.kaggle.com/code/tantranmanh/v23c-d1-dev14/versions/1) | 59847507 | COMPLETE | 0,00935 | -0,1068% |
<!-- scores:end -->

**A đạt 0,00934**, bằng điểm public hiển thị của v23c + T11. So với v23c, A giảm 0,2137% và D1 giảm 0,1068% trên Kaggle. Trên dev_14, mức giảm tương ứng là 1,3878% và 0,0660%. A dẫn trước D1 trên cả hai tập, nhưng khoảng cách trên Kaggle chỉ là 0,00001.

[Danh sách bài nộp](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/submissions) · [Dữ liệu đối chiếu](kaggle.csv) · [Notebook A](../../kaggle_submission/v23c/A.ipynb) · [Notebook D1](../../kaggle_submission/v23c/D1.ipynb)

## Kết quả trên dev_14

Bảy lô Kaggle chạy 14 cặp tòa nhà và thời tiết trên 8 tòa. Mỗi ca chạy 6 bộ điều khiển trong 30 ngày với cùng seed 71004. Tổng cộng 84 lượt và 725.760 bước. [Bảng kiểm tra](dev14/kiem_tra.csv) lưu mã băm trạng thái đầu, lịch người, phân bố theo phòng và lệnh điều khiển.

| Phương án | Điểm trung bình | Δ so với v23c | Thắng / hòa / thua | Ca vượt ngưỡng tiện nghi | Khoảng tin cậy 95% của Δ |
|---|---:|---:|---:|---:|---:|
| **A** | **0,008915162** | **−1,3878%** | 12 / 1 / 1 | 1 | −2,119% đến −0,530% |
| ADB | 0,008922449 | −1,3072% | 12 / 0 / 2 | 1 | −2,003% đến −0,457% |
| AD | 0,008923055 | −1,3005% | 12 / 0 / 2 | 1 | −2,000% đến −0,371% |
| D1 | 0,009034660 | −0,0660% | 12 / 0 / 2 | 0 | −0,097% đến −0,040% |
| AM | 0,009036824 | −0,0421% | 10 / 0 / 4 | 1 | −0,074% đến −0,009% |
| v23c | 0,009040629 | — | — | — | — |

**Vì sao A dẫn đầu?** Trước 06 giờ, A tăng chi phí quy đổi vào điểm trung bình thêm 0,00018747. Riêng khung 06–10 giờ đã giảm 0,00023728, đủ bù phần tăng trước ca. A hòa tại 0610/Denver và thua 0,3752% tại 0610/Phoenix. Khi lần lượt bỏ từng tòa, mức cải thiện vẫn đạt 1,1375–1,8237%.

**Có nên ghép các thay đổi?** AD ghép A với D1, thắng A ở 9 ca nhưng điểm trung bình cao hơn 0,0885%. Phạt tiện nghi tại Phoenix và Singapore làm đảo chiều kết quả. Thêm B vào AD chỉ giảm 0,0068%, thắng 2 ca và thua 11 ca. AM điều chỉnh biên dần về 0, thua D1 ở 11 ca. Dữ liệu hiện có ủng hộ giữ A độc lập.

Điểm từng lượt bằng trị tuyệt đối của phần thưởng trung bình. Mỗi ca có trọng số như nhau. Δ bằng 100 × (điểm mới / điểm nền − 1). Khoảng tin cậy dựa trên 20.000 lần lấy mẫu lại theo tòa, chỉ phản ánh biến thiên giữa các tòa trong mẫu với một seed. Ngưỡng T6 đánh dấu ca có phần tăng phạt tiện nghi vượt 25% phần tiết kiệm năng lượng và carbon quy đổi, với mức tiết kiệm tối thiểu tính bằng 0. Đây là tiêu chí nội bộ.

[Bảng so sánh từng cặp](dev14/ket_qua.csv) · [Kết quả từng ca](dev14/tung_ca.csv) · [Danh sách ca](dev14/cases.json)

## Từ vòng sàng lọc T6 đến dev_14

T6 dùng 10 tòa, hai seed 73001 và 73002, mỗi lượt 7 ngày. Điểm nền trên 20 cặp là 0,014564224. D1 dẫn đầu T6 nhưng có 3 lượt vượt ngưỡng tiện nghi. Tập tòa, thời tiết và độ dài mô phỏng thay đổi ở dev_14 nên thứ hạng có thể khác. Chỉ so với điểm nền trong cùng tập.

| Nhánh và báo cáo T6 | Δ trên T6 | Kết luận và phân tích tiếp trên dev_14 |
|---|---:|---|
| [A · Làm mát sớm thích ứng](../tracks/v23c_lead.md) | −0,0461% | [Đo chi phí trước ca và rủi ro nóng buổi chiều](../tracks/dev14_A.md) |
| [B · Phát hiện phòng có nguy cơ quá nóng](../tracks/v23c_risk.md) | −0,0181% | [Tách đóng góp của B bằng cách so ADB với AD](../tracks/dev14_B.md) |
| [C · Ước lượng nhiệt từng vùng bằng RLS](../tracks/v23c_rls.md) | +0,0009% | [Kiểm tra mã, trạng thái sau reset và dữ liệu ghép cặp](../tracks/dev14_C.md) |
| [D · Điều chỉnh biên làm mát theo giờ](../tracks/v23c_margin.md) | −0,0618% | [Đối chiếu D1 và AM với v23c](../tracks/dev14_D.md) |
| [E · Giữ nhiệt độ tối thiểu 5°C](../tracks/v23c_frost.md) | +3,4306% | [Kiểm tra thời gian dưới ngưỡng ở Denver](../tracks/dev14_E.md) |
| [F · Độ nhạy theo lịch người](../tracks/v23c_seeds.md) | — | [Đánh giá độ ổn định theo tòa và seed](../tracks/dev14_F.md) |
| [G · Khởi động sưởi thích ứng](../tracks/v23c_heating.md) | 0,0000% | [Kiểm tra tiêu thụ khí đốt và thiếu nhiệt](../tracks/dev14_G.md) |
| [H · Dự báo nhiệt độ ngoài trời](../tracks/v23c_oat.md) | 0,0000% | [Phân tích tương tác giữa A và D1](../tracks/dev14_H.md) |

F đo độ ổn định trên 4 seed và 4 lượt đối chứng bổ sung. Riêng 1015/Minneapolis chiếm 89,1% phương sai khi lấy seed độc lập. G và H không thay đổi lệnh trên 20 cặp T6. Chỉ sáu cấu hình trong bảng dev_14 được chạy ở vòng sau. Các báo cáo theo nhánh lưu nhận định tại từng thời điểm.

**Giới hạn về nhiệt độ.** Cả sáu cấu hình dev_14 đều có phòng dưới 0°C trong 132 giờ 35 phút tại 0610/Denver. Phương án E giữ sàn 5°C chỉ được đo trên T6. Cần đối chiếu quy định của ban tổ chức trước khi kết luận về tính hợp lệ.

[Xếp hạng T6](t6/xep_hang.csv) · [Chi tiết T6](t6/diem_tung_ca.csv) · [Lịch người tại Minneapolis](../tracks/v23c_seeds_1015/README.md) · [Phân tích phòng 1015](../tracks/v23c_p0_1015/README.md)

## Tái lập và cập nhật

- [Notebook T6 đã chạy](../../notebooks/v23c_t6/) và [7 lô dev_14](../../notebooks/dev14/) lưu phiên bản dùng để đo. Các notebook ở cấp trên có thể chứa sửa đổi sau thử nghiệm.
- [Mã từng nhánh](../../research/energy/) và [mã ghép dev_14](../../research/energy/v23c_dev14/) đi kèm [11 notebook định dạng nộp bài](../../kaggle_submission/v23c/). F dùng lại v23c làm đối chứng.
- Các ZIP đầu ra mô phỏng, khóa API và cấu hình tài khoản ở ngoài Git. Đặt ZIP T6 theo thư mục A đến H trong `experiments/v23c/t6/`, ZIP dev_14 theo thư mục 1 đến 7 trong `experiments/v23c/dev14/results/`. Sao chép [cases.json](dev14/cases.json) vào `experiments/v23c/dev14/`.
- Từ thư mục gốc, dùng Python 3.11 và NumPy để tạo lại năm bảng CSV cạnh dữ liệu nguồn. Lệnh cuối dùng Kaggle CLI đã đăng nhập để cập nhật hai bài nộp theo ID.

```powershell
python research/energy/v23c_dev14/compare_t6.py experiments/v23c/t6
python research/energy/v23c_dev14/analyze_dev.py
python tools/update_v23c_scores.py
```

Đã đối chiếu năm bảng với kết quả tính lại từ ZIP. Bộ đóng gói qua 8 kiểm thử. Kiểm tra 576 bước giả đối chiếu lệnh notebook với mã Python tương ứng. Các kiểm tra này không dự đoán điểm thi.
