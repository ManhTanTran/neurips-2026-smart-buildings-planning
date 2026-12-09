# V3 CMA + nước nóng theo tải coil

Công thức 4C chọn điểm đặt theo tải coil có thể giảm gas sau khi tính lượng nhiệt còn trong bồn. Đối chứng là `energy-hbd-cma.ipynb`, điểm Kaggle **0.00944**.

| Ngày | Phép thử | Kết quả |
|---|---|---|
| 10/12/2026 | Khóa hai ca train và tiêu chí | Atlanta để đo đáp ứng vật lý khi sưởi, Phoenix để phát hiện hồi quy khi làm mát. [Manifest pilot](../../experiments/energy/coil-hot-water/manifest.json) |

**Đang chạy pilot.** Điều kiện nộp Kaggle gồm đáp ứng vật lý khi bơm chạy, giảm gas toàn kỳ sau hiệu chỉnh nhiệt bồn, giữ tiện nghi từng ca trong sai số số học và cải thiện điểm ghép cặp.
