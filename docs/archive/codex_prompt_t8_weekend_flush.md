# Prompt Codex T8: xả nhiệt sớm đêm Chủ nhật

Bạn là kỹ sư điều khiển HVAC, làm theo kiểu đo trước, tối ưu sau. Repo ở `.` (Windows, PowerShell). Trả lời và viết báo cáo bằng tiếng Việt UTF-8.

## Câu hỏi cần trả lời

Trên nền `v6_preflush` (Kaggle 0.00941), cho phép làm mát bằng gió ngoài bắt đầu sớm hơn trong **đêm Chủ nhật rạng sáng thứ Hai** có làm giảm điểm không? Điểm càng thấp càng tốt.

**Lý do thử:** cuối tuần nhiệt tích trong tường và sàn. Ở nhiều ca dev của v7, thứ Hai chiếm khoảng 25–27% tổng điểm, cao hơn các ngày thường khác. Một phần có thể do trạng thái đầu ca hoặc do số thứ Hai nhiều hơn, nên phải tách hai yếu tố này.

**Khác với các thử nghiệm cũ:**
- v6 dùng cửa sổ 3,5 giờ cho mọi ngày.
- T6 chỉ dò cửa sổ quanh 3–4 giờ.
- E3 (làm mát đêm) chưa từng kích hoạt.
- `v6-preflush-duration` thử **rút ngắn** thời gian xả. Track này thử **bắt đầu sớm hơn**.

## Chạy ở đâu

**Mọi mô phỏng chạy trong một notebook Kaggle CPU. Không chạy mô phỏng nào trên máy này**, vì RAM không đủ. Trên máy chỉ viết mã, kiểm tra cú pháp, đóng gói và đọc kết quả. Notebook này dùng để đo, **không phải bài nộp** và không tốn lượt nộp.

## Đọc trước

- Nhánh `track/t6-kaggle`: `tools/build_t6_kaggle.py` và `notebooks/t6_v20_kaggle.ipynb`. Dùng lại cách đóng gói, kiểm tra SHA-256, cài thư viện Python 3.12 và lưu checkpoint.

- `hvac/policies/v6_preflush/mixin.py`, `hvac/policies/v1_modular/schedule.py`, `hvac/registry.py`
- `research/energy/study.py`, `research/energy/breakdown.py`
- `docs/experiments/preflush.md`, `docs/experiments/v6-preflush-duration.md`, `docs/score_improvement_plan.md` (mục E3)

## Quy tắc

- Làm trong worktree riêng, nhánh `track/t8` tạo từ commit `da778c9`. Nếu nhánh đã có thì dùng lại. Cách nối `starter-kit` và dữ liệu cục bộ làm giống các worktree track khác.
- Không sửa `starter-kit/`, `v1_modular/`, `v6_preflush/` hay policy của track khác. Không ghi `hvac/versions.json`, `docs/VERSIONS.md`.
- Không dừng tiến trình nào không do bạn tạo, kể cả T6.
- Không dùng seed 17321, không dùng tập D5 hay eval_suite. Policy không giữ trạng thái giữa các kịch bản và chỉ dùng quan sát tại thời điểm quyết định.
- Không đọc hay in `kaggle_api.txt`. Không tự tải lên, chạy notebook hay nộp Kaggle. Chủ dự án làm các việc đó. Commit trên `track/t8`, **hỏi trước khi push**.

## Bước 1. Viết policy

Tạo `hvac/policies/v21_weekend_flush/`, kế thừa `V6Policy`, thêm đúng hai tham số:

| Tham số | Ý nghĩa | Mặc định |
|---|---|---|
| `WEEKEND_WINDOW_HOURS` | Cửa sổ xả, chỉ áp dụng khi `wait` đang đếm tới 06:00 thứ Hai. Các đêm khác giữ 3,5 giờ | 3,5 |
| `WEEKEND_OAT_ADVANTAGE_K` | Mức gió ngoài phải mát hơn phòng trong phần cửa sổ sớm hơn 3,5 giờ | 1,0 |

- Thứ Hai là `day = 0`. Với cửa sổ 7 giờ, xả sớm nhất lúc 23:00 Chủ nhật. Với 11 giờ là 19:00 Chủ nhật.
- Ngưỡng `WEEKEND_OAT_ADVANTAGE_K` phải có hiệu lực ở cả `_targets` và `_outside_air_plan`.
- Giữ nguyên mọi điều kiện an toàn của v6: giới hạn lạnh, điều kiện tòa trống, điều kiện nhiệt độ ngoài trời 24 giờ, áp suất 200 Pa. Giữ cả `WARM_MARGIN_K` và ghi số bước bị chính điều kiện này chặn.
- Không chép lại cả khối logic v6 nếu chỉ cần ghi đè phần nhỏ.

**Kiểm tra bắt buộc, chạy trong notebook Kaggle:** với giá trị mặc định 3,5 giờ và 1,0 K, lệnh khớp từng byte với `v6_preflush` qua 576 bước trên `building_train_8/denver_6`, seed 72001. Nếu lệch thì notebook dừng ngay.

## Bước 2. Đóng gói notebook đo

- `tools/build_t8_kaggle.py` tạo `t8_input.zip`: mã nền v6 và v21, bộ chạy điểm, mã starter kit đã khóa commit, bảy kịch bản bên dưới và file thời tiết của chúng. Không đưa vào `kaggle_api.txt`, eval_suite, D5 hay dữ liệu cá nhân.
- `notebooks/t8_weekend_flush_kaggle.ipynb` tự chạy Bước 3 đến 5 trong một lần **Save & Run All**. Chọn ca, nhánh và quy tắc quyết định được ghi cứng trước khi chạy.
- Đầu notebook chạy thử 4 bước để báo lỗi môi trường sớm, rồi mới kiểm tra lệnh khớp và chạy các lượt dài.
- Số tiến trình song song bằng số nhỏ hơn giữa số CPU và RAM trống chia 2,5 GB, ít nhất là 1.
- Lưu kết quả sau mỗi ca vào `t8_checkpoint.zip`, đặt giới hạn phiên 8 giờ và cho phép chạy tiếp từ checkpoint.
- Đầu ra: `t8_result.json`, `t8_summary.md`, `t8_checkpoint.zip`.
- Viết kèm hướng dẫn ngắn cho chủ dự án: tạo Dataset **riêng tư** từ `t8_input.zip`, gắn vào notebook, đặt CPU, bật Internet, chạy và tải đầu ra về.

**Sau bước này, dừng và chờ chủ dự án gửi lại `t8_result.json` cùng `t8_checkpoint.zip`.** Nêu đường dẫn và SHA-256 của gói.

## Bước 3. Chọn ca và kiểm tra cơ hội

Mọi ca train công khai bắt đầu lúc 06:00 Chủ nhật.

- **Ca sàng lọc:** `building_train_7/denver_5`, `building_train_2/atlanta_3`, `building_train_7/phoenix_3`, `building_train_5/fairbanks_5`.
- **Ca xác nhận, chưa được xem cho tới khi khóa ứng viên:** `building_train_8/denver_6`, `building_train_8/phoenix_4`, `building_train_1/denver_7`.

Chạy nền v6 trên bốn ca sàng lọc, **2.592 bước** (9 ngày, gồm hai thứ Hai trọn vẹn), seed 72001. Với mỗi đêm Chủ nhật, báo số bước từ 19:00 tới 02:30 mà gió ngoài đủ mát, phòng còn trên giới hạn lạnh và điều kiện của v6 cho phép xả.

**Dừng sớm** nếu cả bốn ca đều có 0 bước cơ hội. Khi đó ghi rõ điều kiện nào đã chặn, không tự nới thêm điều kiện.

## Bước 4. Sàng lọc

| Nhánh | Cửa sổ | Chênh nhiệt tối thiểu ở phần xả sớm |
|---|---:|---:|
| A (nền) | 3,5 giờ | 1,0 K |
| B | 7 giờ | 2,0 K |
| C | 11 giờ | 2,0 K |

- Mức 2,0 K là giả định ban đầu: ước tính điểm hòa với điện quạt khoảng 1,3 K, cộng phần hơi mát thất thoát trước 06:00. Hãy kiểm tra lại từ mã quạt và máy lạnh. Nếu mức hòa vốn khác nhiều, báo lại **trước khi** đóng gói notebook.
- Dùng lại kết quả A từ Bước 3. Cùng ca, seed và 2.592 bước. Kiểm tra `occupancy_sha` trùng nhau giữa các nhánh.
- Không thêm nhánh sau khi đã thấy điểm.

Với từng ca, báo:
- Δ tổng điểm và Δ tiện nghi, năng lượng, carbon, tính cả 9 ngày;
- Δ riêng cho **thứ Hai thứ nhất** và **thứ Hai thứ hai**, tính từ 19:00 Chủ nhật tới 19:00 thứ Hai;
- Δ từ 19:00 thứ Hai trở đi, để biết có phải trả lại phần tiết kiệm không;
- điện quạt tăng và điện máy lạnh giảm, theo kWh;
- số bước xả sớm và nhiệt độ phòng thấp nhất trước 06:00.

## Bước 5. Quyết định

Chọn B hoặc C theo Δ trung bình trên bốn ca. **Đi tiếp khi đủ cả bốn điều kiện:**
1. Tổng điểm trung bình giảm ít nhất 0,2%.
2. Không ca nào tăng quá 0,3%.
3. Phạt tiện nghi tăng không quá 25% phần tiết kiệm năng lượng và carbon.
4. Δ ở thứ Hai thứ hai cũng giảm. Nếu chỉ thứ Hai đầu giảm thì lợi ích có thể đến từ trạng thái đầu ca.

Nếu không đạt thì dừng và viết báo cáo. Nếu đạt, khóa SHA-256 của mã và tham số, rồi chạy A và ứng viên **đúng một lần** trên ba ca xác nhận. Ứng viên phải giảm điểm trung bình và đạt điều kiện 2, 3.

## Bước 6. Đóng gói bài nộp, chỉ khi qua xác nhận

- Tạo `kaggle_submission/v21_weekend_flush.ipynb` từ `v6_rule` cộng đúng lớp này.
- Lệnh của notebook khớp từng byte với policy khi phát lại quan sát đã lưu của một ca có xả sớm, 2.592 bước. Vì vậy notebook đo phải lưu quan sát và lệnh của ứng viên trên ca này. Phát lại quan sát không cần chạy simulator trên máy.
- Thời gian tối đa 8 ms/bước, không có bước dùng lệnh dự phòng do lỗi.
- Ghi SHA-256, nguồn và giấy phép Apache-2.0 của HBD.
- **Dừng và chờ chủ dự án nộp.** So với v6 (0.00941): ≤ 0.00939 là có lợi, 0.00940–0.00942 là hòa, ≥ 0.00943 là loại.

## Sản phẩm

- `reports/tracks/t8.md` và `reports/tracks/t8.json`. Mở đầu bằng kết luận: đi tiếp hay dừng, Δ trung bình, số ca.
- Bảng theo đêm gồm: ca, ngày, giờ bắt đầu xả, nhiệt độ ngoài trời, nhiệt độ phòng, Δ điểm của A/B/C. Bảng này cho biết cửa sổ tốt nhất có **thay đổi giữa các đêm** hay không, tức là ML có gì để học. Chỉ báo cáo, chưa huấn luyện mô hình.
- Nêu rõ phần nào chưa kiểm tra được và lý do.
