# Đo tốc độ mô phỏng CPU trên Kaggle

**Kaggle giảm thời gian mỗi bước 7.86% trên ca công khai đã đo**, tương đương tốc độ mô phỏng 1.085 lần mốc cục bộ.

| Chỉ số | Máy cục bộ | Kaggle |
|---|---:|---:|
| Thời gian mỗi bước | 59.31 ms | 54.64 ms |
| Số bước | 8.640 | 8.640 |
| Tổng reward | -184.422067451815 | -184.422067451815 |

Hai lượt dùng Hybrid P5, cùng cấu hình, commit starter kit và Python 3.12.13 trên ca building_train_8/atlanta_1 với 30 zone. Đã xác minh reward, năm phiên bản thư viện tính toán và hash mã controller khớp. Mốc cục bộ lấy từ lượt P5 đã hoàn tất trên Intel Core i7-12700F. CPU Kaggle báo Intel Xeon 2,20 GHz.

Riêng phần đánh giá trên Kaggle mất 8.43 phút, tính từ lúc gọi evaluator, sau bước tải và cài môi trường. Mốc cục bộ dùng thời gian vòng lặp của evaluator để so cùng phạm vi. Kết quả đo trên một ca, một worker. Các topology lớn ở D4, tốc độ nhiều worker và thời gian xếp hàng trên Kaggle cần phép đo riêng để dự báo tổng thời gian chính xác.

Phiên bản 1 dừng ở khâu tạo môi trường vì uv sync với tùy chọn locked yêu cầu cập nhật lockfile. Phiên bản 2 dùng tùy chọn frozen, giữ phiên bản thư viện theo lockfile và đã hoàn tất. Đây là notebook CPU riêng tư, chạy trên dữ liệu công khai.

[Mốc cục bộ](local_reference.json) · [Kết quả Kaggle](kaggle_cpu_result.json) · [Notebook Kaggle v2](https://www.kaggle.com/code/tantranmanh/smart-buildings-p5-cpu-20261205-154905)
