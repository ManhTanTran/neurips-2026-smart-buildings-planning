# P3.6 — Nhận biết phòng trống sau 15 phút

Lần chấm ngày 5/12/2026 dùng 160 lượt huấn luyện và đúng 20 lượt chọn mô hình của P3 trước đó. Đã đối chiếu từng tệp chấm với SHA-256 đã khóa. Mô hình dùng cửa sổ từ t−3 đến t+3 quanh biến cố ở t và chỉ đưa ra dự đoán sau khi quan sát đến t+3. Nhãn thật dùng để huấn luyện và chấm. Hai tầng mô hình nhận biết phòng có người ra/vào, sau đó ước lượng xác suất phòng trống. Xác suất được hiệu chỉnh từ dự đoán ngoài nhóm tòa huấn luyện.

## Kết quả trên 20 lượt chọn mô hình

Các số đo dưới đây dùng quy tắc lợi ích P4.1, mức nới 1,5 K, trong khung 13–19 giờ khi tổng người quan sát còn dương.

| Khí hậu | Bước | Độ phủ | Tỉ lệ nhầm | Lợi ích ròng ước tính / 1.000 bước |
| --- | ---: | ---: | ---: | ---: |
| Atlanta | 1.440 | 24,830% | 0,373% | +0,002602 |
| Denver | 1.368 | 3,455% | 0,000% | +0,033063 |
| Fairbanks | 1.368 | 3,741% | 0,000% | +0,044319 |
| Phoenix | 1.440 | 22,744% | 0,020% | +0,203059 |
| Singapore | 1.440 | 47,144% | 0,053% | +0,306625 |
| **Toàn bộ** | **7.056** | **18,411%** | **0,109%** | **+0,119551** |

Đã nhận đúng 18.265 trong 99.205 mẫu phòng trống và chọn nhầm 20 mẫu phòng còn người. Trong buổi chiều đầu tiên có người, độ phủ là 14,238%, nhầm 0/3.033 và lợi ích ròng ước tính là +0,134787 trên 1.000 bước. Trong 24 giờ đầu, cả 20 lượt đều không có bước đủ điều kiện.

AUC nhận biết phòng có người di chuyển là 0,9757. Bỏ điều kiện lợi ích và quét ngưỡng ngay trên tập chấm cho độ phủ tối đa 32,20% với tỉ lệ nhầm 0,91%. Đây là mức đo trên tập đã dùng để chọn ngưỡng. Kết quả 18,41% vẫn dưới ngưỡng 50% của P3. Kế hoạch sửa đổi dùng phép chấm theo cặp P4.0 ở Singapore và Atlanta để xác định khả năng giảm điểm thực tế.

## Phạm vi và dữ liệu đối chiếu

Phép chấm này dùng quy tắc P4.1 trên các lượt ghi sẵn. Controller thử ở P4.0 có giữ nới nhiệt khi lợi ích còn đủ và tạo ra quỹ đạo nhiệt độ mới. Vì vậy, độ phủ và mức giảm điểm của P4.0 được đo riêng. Lần huấn luyện sẵn có chạy scikit-learn trong môi trường Python 3.12 của simulator để dùng cùng phiên bản thư viện khi đọc checkpoint.

Checkpoint SHA-256 `8561643238fc2b166e695aafc13d0bd425e51874cdcb71d4401e3df753b14b60`. Kết quả thô ở `experiments/occupancy/p3/online/locked-selection.json`.

Rà lại thảo luận Round 2 ngày 5/12/2026. Ban tổ chức đã cấm phát lại lịch người theo seed và chưa trả lời trực tiếp câu hỏi về suy luận theo phòng chỉ từ quan sát và metadata. [Phản hồi về seed](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/752678) · [Câu hỏi theo phòng](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/760659)
