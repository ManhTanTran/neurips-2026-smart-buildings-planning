# P3 — Chấm lại sau một lần tăng dữ liệu

Báo cáo này ghi kết quả của mô hình dùng cửa sổ kết thúc tại t. Kế hoạch ngày 5/12/2026 mở lại P3 với mô hình chờ đến t+3. Xem [kết quả P3.6](p3_online.md) để theo dõi nhánh mới.

## Luật Round 2

Luật và mục Data của Kaggle cho phép tạo dữ liệu huấn luyện từ simulator công khai. Trong thread về seed, đồng tổ chức Ayush Rai cấm phát lại mô hình người theo seed và yêu cầu policy chỉ dựa trên điều nó quan sát được. Thread hỏi riêng về suy luận theo phòng và thread cập nhật Round 2 chưa có câu trả lời trực tiếp cho phương pháp này. P3 chạy cục bộ theo cách hiểu rằng suy luận nhân quả từ quan sát hợp lệ và metadata công khai phù hợp với giới hạn đó. Cần kiểm tra lại thread trước P6. [Luật](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/rules) · [Dữ liệu](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/data) · [Phản hồi về seed](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/752678) · [Câu hỏi theo phòng](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/760659) · [Cập nhật Round 2](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/761628)

## Thiết kế

160 lượt huấn luyện, bổ sung 80 lượt từ kế hoạch P2 ban đầu. Giữ đúng 20 lượt chọn mô hình, đã đối chiếu seed, đường dẫn và SHA-256 từng tệp. Nhóm chọn mô hình có bốn lượt mỗi khí hậu. Tách trạng thái theo từng lượt. Nhãn P2 chỉ dùng làm mục tiêu và để chấm. Các đặc trưng dùng bộ quan sát công khai, lịch sử sáu bước của lưu lượng và nhiệt sưởi ước lượng từ cảm biến, cùng phần dư ARX và phần dư so với nhóm AHU. Cửa sổ phát hiện biến cố có 12 quan sát kết thúc ở bước hiện tại. Đầu ra điều chỉnh tổng kỳ vọng đúng bằng tổng người quan sát và chỉ đổi theo chiều của lịch đến/về. Đánh giá trên nhóm chọn mô hình cũng dùng để hiệu chỉnh xác suất và chọn ngưỡng, do đó kết quả là kiểm định phát triển trên tòa chưa học.

Các bảng dùng khung 13–19h khi tổng người quan sát còn dương. Tỉ lệ nhầm là số phòng còn người trong số phòng được chọn để nới. Dấu — nghĩa là mẫu số bằng 0. Lợi ích ròng dùng nhãn hiện tại để ước tính điểm trên 1.000 bước đủ điều kiện. Dùng d = 1,5 K, quy đổi tuyến tính mức tiết kiệm từ 4 K và chia theo số phòng. Phạt một phòng vẫn có người theo số người thực trong phòng. Đây là ước tính P4.1, cần phép chấm simulator theo cặp để biết điểm controller.

## Kết quả

| Mô hình | Độ phủ | Tỉ lệ nhầm | Khí hậu có lợi ích dương | Qua P3 |
| --- | ---: | ---: | ---: | --- |
| Chỉ dùng tổng người | 0.00% | — | 0/5 | Không |
| Gradient boosting | 0.00% | — | 0/5 | Không |
| GRU 32 | 0.00% | — | 0/5 | Không |
| GRU 32 + thông tin AHU | 0.00% | — | 0/5 | Không |

### Gradient boosting

Nhiệt độ hiệu chỉnh 1.199. Ngưỡng xác suất bổ sung 0.000. Khí hậu đạt đủ ba tiêu chí riêng không có.

| Khí hậu | Bước | Phát hiện đúng | Nhầm | Độ phủ | Tỉ lệ nhầm | Lợi ích ròng / 1.000 bước |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Toàn bộ | 7,056 | 0 | 0 | 0.00% | — | +0.000000 |
| Atlanta | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |
| Denver | 1,368 | 0 | 0 | 0.00% | — | +0.000000 |
| Fairbanks | 1,368 | 0 | 0 | 0.00% | — | +0.000000 |
| Phoenix | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |
| Singapore | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |

### GRU 32

Nhiệt độ hiệu chỉnh 1.068. Ngưỡng xác suất bổ sung 0.000. Khí hậu đạt đủ ba tiêu chí riêng không có.

| Khí hậu | Bước | Phát hiện đúng | Nhầm | Độ phủ | Tỉ lệ nhầm | Lợi ích ròng / 1.000 bước |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Toàn bộ | 7,056 | 0 | 0 | 0.00% | — | +0.000000 |
| Atlanta | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |
| Denver | 1,368 | 0 | 0 | 0.00% | — | +0.000000 |
| Fairbanks | 1,368 | 0 | 0 | 0.00% | — | +0.000000 |
| Phoenix | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |
| Singapore | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |

### GRU 32 + thông tin AHU

Nhiệt độ hiệu chỉnh 1.068. Ngưỡng xác suất bổ sung 0.000. Khí hậu đạt đủ ba tiêu chí riêng không có.

| Khí hậu | Bước | Phát hiện đúng | Nhầm | Độ phủ | Tỉ lệ nhầm | Lợi ích ròng / 1.000 bước |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Toàn bộ | 7,056 | 0 | 0 | 0.00% | — | +0.000000 |
| Atlanta | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |
| Denver | 1,368 | 0 | 0 | 0.00% | — | +0.000000 |
| Fairbanks | 1,368 | 0 | 0 | 0.00% | — | +0.000000 |
| Phoenix | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |
| Singapore | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |

#### 24 giờ đầu

| Khí hậu | Bước | Phát hiện đúng | Nhầm | Độ phủ | Tỉ lệ nhầm | Lợi ích ròng / 1.000 bước |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Toàn bộ | 0 | 0 | 0 | — | — | — |
| Atlanta | 0 | 0 | 0 | — | — | — |
| Denver | 0 | 0 | 0 | — | — | — |
| Fairbanks | 0 | 0 | 0 | — | — | — |
| Phoenix | 0 | 0 | 0 | — | — | — |
| Singapore | 0 | 0 | 0 | — | — | — |

#### Buổi chiều đầu tiên có người

| Khí hậu | Bước | Phát hiện đúng | Nhầm | Độ phủ | Tỉ lệ nhầm | Lợi ích ròng / 1.000 bước |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Toàn bộ | 1,440 | 0 | 0 | 0.00% | — | +0.000000 |
| Atlanta | 288 | 0 | 0 | 0.00% | — | +0.000000 |
| Denver | 288 | 0 | 0 | 0.00% | — | +0.000000 |
| Fairbanks | 288 | 0 | 0 | 0.00% | — | +0.000000 |
| Phoenix | 288 | 0 | 0 | 0.00% | — | +0.000000 |
| Singapore | 288 | 0 | 0 | 0.00% | — | +0.000000 |

## Quyết định

Cả ba mức vẫn chưa đạt sau lần tăng dữ liệu. Dừng P3, giữ bản P0 ColdTankPolicy.

## Khả năng phát hiện khi bỏ điều kiện lợi ích

Quét toàn bộ ngưỡng xác suất để đo mức độ phủ tối đa với tỉ lệ nhầm ≤1%. Chọn ngưỡng trực tiếp trên tập chọn mô hình nên đây là phép kiểm lạc quan trên cùng dữ liệu, dùng để kiểm tra ảnh hưởng của điều kiện lợi ích. Đã nạp lại checkpoint và tái lập các bảng chính.

| Mô hình | Đầu ra | ROC-AUC | Độ phủ tối đa ở ≤1% nhầm |
| --- | --- | ---: | ---: |
| Gradient boosting | Khớp tổng người | 0.775 | 0.00% |
| GRU 32 | Khớp tổng người | 0.797 | 0.04% |
| GRU 32 | GRU trực tiếp | 0.797 | 0.07% |
| GRU 32 + thông tin AHU | Khớp tổng người | 0.797 | 0.09% |
| GRU 32 + thông tin AHU | GRU trực tiếp | 0.796 | 0.01% |

Mức phủ cao nhất trong phép quét tăng từ 0,040% ở lần đầu lên 0,095% sau khi tăng dữ liệu. GRU có thông tin AHU nhận đúng 94 trong 99.205 mẫu phòng trống mà không chọn nhầm trên tập chọn mô hình, ở ngưỡng chọn trực tiếp trên tập này và bỏ điều kiện lợi ích. Mức phủ vẫn cách xa mục tiêu 50%.

## Xác minh lần chạy

Tập huấn luyện gồm 17 tòa, mỗi khí hậu có 16 lượt ColdTank và 16 lượt nới nhiệt độ ngẫu nhiên. Tập chọn mô hình gồm ba tòa khác, với bốn lượt mỗi khí hậu. Một tiến trình mô phỏng thoát giữa chừng sau khi đã lưu 60 lượt. Đợt bổ sung chạy tiếp từ dữ liệu đã lưu, hoàn tất đủ 80 lượt và vượt qua kiểm tra nhãn, độ trễ tổng người và giá trị hữu hạn trước khi huấn luyện.

Đã xác minh 20 seed và đường dẫn chấm khớp manifest P2, SHA-256 của từng tệp chấm khớp bản đã khóa và bảng đối chiếu chỉ dùng tổng người giống hệt vòng đầu. Giữ notebook [P0 ColdTank](../../kaggle_submission/occupancy-p0.ipynb) đã nộp với điểm Kaggle 0,00984 do chủ dự án ghi nhận.
