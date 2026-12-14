# Prompt Codex T10: dò tham số song song trên Kaggle, riêng bộ ấm và bộ lạnh

Bạn là kỹ sư điều khiển HVAC, làm theo kiểu đo trước, tối ưu sau. Repo ở `.` (Windows, PowerShell). Trả lời và viết báo cáo bằng tiếng Việt UTF-8.

Làm ngay tới hết **Bước 3**, rồi dừng và giao notebook. Không cần chờ điểm Kaggle của A, B, C.

## Câu hỏi cần trả lời

Trên nền `v6_preflush` (Kaggle 0.00941, điểm càng thấp càng tốt), hai bộ hằng số riêng cho trời ấm và trời lạnh có giảm điểm trên các tòa chưa dùng để dò không?

**Bằng chứng hiện có:**
- T6 chạy trên máy: ứng viên `g01-02` (8 hằng số) giảm 0,754% điểm train có trọng số và tốt hơn nền ở 20/20 lượt. T6 sẽ loại nó vì cổng tiện nghi xét riêng từng lượt: có 4 lượt vi phạm, trong đó hai lượt Minneapolis vượt đáng kể. Tính gộp, phạt tiện nghi bằng 33% phần tiết kiệm.
- Notebook công khai une-vie-à-viber, được báo 0.00935, dùng hai bộ hằng số theo thời tiết. Nhóm khối nhiệt và nới nhiệt độ của nó chưa từng được dò trong repo này.
- T6 trên Kaggle chấm tuần tự: 4,5 giờ chưa thử được ứng viên nào.

**Ba điều T10 làm khác T6:**
1. Chấm nhiều ca song song.
2. Dò hai nhóm thời tiết độc lập, mỗi ứng viên chỉ chấm các ca của nhóm đó.
3. Xét tiện nghi trên tổng các ca. Điểm gốc đã gồm phạt tiện nghi, nên không cộng thêm phạt riêng từng lượt.

## Chạy ở đâu

**Mọi mô phỏng chạy trong notebook Kaggle CPU. Không chạy simulator trên máy này**, vì RAM không đủ. Trên máy chỉ viết mã, kiểm thử bằng dữ liệu giả, đóng gói và đọc kết quả tải về.

| Lần | Việc | Kết quả cần |
|---|---|---|
| K1-ấm, K1-lạnh | Hai notebook độc lập, chạy cùng lúc được | Hai bộ hằng số tốt nhất trên tập dò |
| K2 | Chấm bộ ghép đã khóa trên tòa để dành | Quyết định nộp hay dừng |

## Đọc trước

- `hvac/policies/v6_preflush/`, `hvac/policies/v3_cma/constants.py`, `hvac/policies/v1_modular/`, `hvac/registry.py`
- Nhánh `track/t6-kaggle`: `tools/build_t6_kaggle.py`, `notebooks/t6_v20_kaggle.ipynb`, `research/energy/{tune_v16,run_t6_train,breakdown}.py`, `reports/tracks/t6_synthetic_manifest.json`. Dùng lại cách đóng gói, kiểm tra SHA-256, cài thư viện Python 3.12 và checkpoint.
- Các tòa sinh: `~\.codex\worktrees\t6\neurips-2026-smart-buildings-planning\experiments\synthetic\t6\`. Chỉ đọc.
- `.\tools\build_v23_kaggle.py` (chưa commit, chỉ đọc): có sẵn hằng số `MILD`, `COLD`, `T6_G01_02`, lớp đổi bộ `WeatherRegime` và cách tạo notebook từ `v6_rule.ipynb`.

## Quy tắc

- Làm trong worktree riêng, nhánh `track/t10` tạo từ `main` mới nhất (`f26f181` hoặc sau đó). Chỉ lấy từng file cần thiết từ nhánh khác, không gộp cả nhánh.
- Không sửa `starter-kit/`, `v1_modular/`, `v6_preflush/` hay file của track khác. Không ghi `hvac/versions.json`, `docs/VERSIONS.md`, `docs/FLOW.md`, `docs/experiments/flow.json`.
- Không dừng tiến trình nào không do bạn tạo, kể cả T6 và T9.
- Không dùng seed 17321, không dùng D5 hay `eval_suite`.
- Policy chỉ dùng quan sát và metadata được cung cấp, không giữ trạng thái giữa các kịch bản, không đọc thời tiết tương lai, không đối chiếu thời tiết với dữ liệu bên ngoài, không dựng lại lịch người.
- Không đọc hay in `kaggle_api.txt`. Không tự tải lên, chạy notebook hay nộp Kaggle.
- Không chạy mã của notebook une-vie. Chỉ dùng các giá trị hằng số đã chép trong `build_v23_kaggle.py`. Không đưa `MarkerHBD` vào bất kỳ file nào.
- Commit trên `track/t10`, **hỏi trước khi push**.

## Bước 1. Policy hai bộ hằng số

Tạo `hvac/policies/v24_regime_tuned/`, kế thừa `V6Policy`, giữ nguyên xả gió trước giờ làm và chốt áp suất Phoenix.

- Đổi bộ theo trung bình động 24 giờ của nhiệt độ ngoài trời, giống `WeatherRegime`, nhưng ngưỡng là **−5 °C**, vùng trễ 4 K.
- **Lý do không dùng −16 °C của une-vie:** trong 27 kịch bản sinh, ở ngưỡng đó chỉ các ca `fairbanks_1` và `fairbanks_2` có lúc chuyển sang bộ lạnh. `minneapolis_2` trung bình −9,6 °C lại bị xếp vào bộ ấm, dù nền của nó thuộc nhóm điểm cao nhất (khoảng 0.037).
- Bước đầu tiên chọn bộ ngay theo nhiệt độ hiện tại, không dùng vùng trễ.
- Khi đổi bộ, cập nhật các giá trị đã lưu: `gain0`, `gain` (quy đổi theo `ZONE_J_PER_M2K` và giữ giới hạn 0,35–3 lần), `coupling`.
- `GAIN_STEP_W_PER_M2` được lưu thành `mode_step` lúc reset. T10 không dò tham số này, giữ giá trị v6 ở cả hai bộ.
- `reset()` phải đưa mọi trạng thái về ban đầu, kể cả bộ đang dùng.

**Kiểm thử trên máy bằng quan sát giả:**
- Khi cả hai bộ đều là hằng số v6, lệnh khớp từng byte với `v6_preflush`, có cả đoạn đổi bộ hai chiều.
- Gọi `reset()` rồi phát lại cho ra đúng chuỗi lệnh cũ.
- Cảm biến ngoài trời NaN không gây lỗi và không đổi bộ.

## Bước 2. Bộ dò song song

### Tập ca, mỗi lượt 7 ngày (2.016 bước), một seed người 73001

Bỏ seed thứ hai để dành thời gian cho thêm tòa: trong T6, hai seed của cùng ca cho mức đổi điểm gần giống nhau ở phần lớn ca.

| Nhóm | Dò (K1) | Để dành (K2) |
|---|---|---|
| **Ấm** | 1012/atlanta_3, 1027/atlanta_6, 1007/denver_3, 1028/denver_7, 1010/phoenix_3, 1025/phoenix_5, 1005/singapore_1, 1018/singapore_4 | 1000/atlanta_1, 1019/atlanta_5, 1001/denver_2, 1020/denver_6, 1004/phoenix_1, 1017/phoenix_4, 1011/singapore_3, 1026/singapore_6 |
| **Lạnh** | 1014/fairbanks_1, 1008/fairbanks_2, 1021/fairbanks_2, 1015/minneapolis_2 | 1002/fairbanks_1, 1003/minneapolis_2, 1009/minneapolis_3 |

Tên đầy đủ là `building_<số>/<thời tiết>`. Đối chiếu SHA-256 với manifest T6. Trước khi đóng gói, đọc file thời tiết cục bộ để báo tỷ lệ bước mỗi ca dùng bộ lạnh. Việc này chỉ để kiểm tra phân nhóm, policy không được dùng.

Trong K1, notebook của nhóm nào chỉ đổi bộ hằng số của nhóm đó. Bộ còn lại giữ hằng số v6.

### Tham số, mỗi nhóm 10

| Tham số | Giới hạn | Ấm | Lạnh |
|---|---|:-:|:-:|
| `BASE_MARGIN` | 0 – 0,10 | ✓ | ✓ |
| `MARGIN_SIGMA` | 0 – 4 | ✓ | ✓ |
| `ELECTRIC_WEIGHT` | 1 – 3,5 | ✓ | ✓ |
| `GAIN_RATE` (thang log) | 0,003 – 0,06 | ✓ | ✓ |
| `DISTURBANCE_RATE` | 0,5 – 0,98 | ✓ | ✓ |
| `LEAD_BASE_HOURS` | 0,05 – 0,75 | ✓ | ✓ |
| `LEAD_HOURS_PER_K` | 0 – 0,22 | ✓ | ✓ |
| `MASS_W_PER_M2K` | 5 – 18 | ✓ | ✓ |
| `SETBACK_COLD` | 9 – 16 | — | ✓ |
| `SETBACK_WARM` | 8 – 15 | ✓ | — |
| `EMPTY_CONFIRM_HOURS` | 0,25 – 1,5 | ✓ | — |
| `HOT_WATER_ACTIVE` | 312 – 342 | — | ✓ |

Tham số không có trong bảng của nhóm giữ giá trị v6. Đọc mã để xác nhận từng tham số có tác dụng thật trước khi đóng gói. Nếu có tham số không ảnh hưởng lệnh, báo lại và bỏ nó.

### Hàm mục tiêu

- Mục tiêu là **trung bình điểm gốc của các ca trong nhóm**, vì Kaggle cũng lấy trung bình điểm theo kịch bản. Không nhân trọng số 40% mùa đông như T6.
- Cộng phạt mềm cho ca tăng quá 1% so với v6: `10 × (phần vượt 1%) × điểm nền của ca`.
- Ứng viên được chọn phải giảm điểm trung bình, và không có ca nào tăng quá 1%.
- Với mọi ứng viên, ghi tỷ lệ phạt tiện nghi tăng trên phần năng lượng và carbon tiết kiệm, tính gộp. Chưa dùng tỷ lệ này để loại ở K1.

### Cách tìm

1. Chấm nền v6 trước.
2. Chấm ba điểm neo, chiếu vào giới hạn nếu cần: `g01-02`, `MILD`, `COLD`. Với tham số điểm neo không có, dùng giá trị v6.
3. Chạy CMA-ES từ điểm tốt nhất trong bốn bản trên. Bước đầu 0,15 trên thang đã chuẩn hóa về [0, 1], quần thể 10, seed cố định 74010, tối đa 8 thế hệ.
4. Dừng sớm khi hai thế hệ liên tiếp không cải thiện thêm 0,05%.

### Song song

- Mỗi ca là một tiến trình Python riêng, không dùng thread. Đặt số luồng Numba, OpenMP, OpenBLAS và MKL bằng 1 trước khi import.
- Số tiến trình bằng số nhỏ hơn giữa số CPU và RAM trống chia 3 GB, ít nhất 1. In số CPU và RAM thực tế.
- T6 có khóa `simulation.lock` chỉ cho chạy một lượt. Bộ dò mới không dùng khóa này trong cùng notebook.
- Xếp ca nặng chạy trước. Tòa 43–77 phòng mất khoảng 150–360 giây mỗi lượt trong lần T6 trên Kaggle.
- Mỗi lượt ghi biên nhận JSON nguyên tử, có SHA-256 mã, tham số, ca, seed, `initial_sha`, `occupancy_sha`, `action_sha` và ba thành phần điểm.
- Ứng viên và nền phải trùng `initial_sha` và `occupancy_sha`. Sai thì dừng.

### Phiên Kaggle

- Giới hạn 8 giờ, dừng trước hạn và lưu checkpoint. Phiên sau gắn checkpoint và tiếp tục đúng dãy CMA-ES.
- Sau khi chấm nền, in ước tính: giây mỗi ứng viên, số ứng viên kịp trong phiên, thời gian cần cho kế hoạch.
- **Nếu không kịp 30 ứng viên trong 8 giờ, vẫn chạy tiếp** và ghi rõ cần mấy phiên. Không tự giảm số ca.

### Kiểm tra bắt buộc ở đầu notebook

1. Chạy thử 4 bước để báo lỗi môi trường sớm.
2. Với hằng số v6, v24 khớp từng byte lệnh với `v6_preflush` qua 576 bước: nhóm ấm dùng `building_1007/denver_3`, nhóm lạnh dùng `building_1014/fairbanks_1`.
3. Chạy song song và chạy riêng cùng một ca phải cho cùng `action_sha` và điểm, qua 576 bước.

Sai bất kỳ mục nào thì dừng và ghi lý do.

## Bước 3. Đóng gói K1 rồi dừng

Kiểm thử trên máy bằng simulator giả: tiếp tục từ checkpoint cho ra đúng dãy ứng viên, tiến trình con lỗi được báo rõ, hết giờ không mất biên nhận.

Giao cho chủ dự án:
- `t10_input.zip`, `notebooks/t10_warm.ipynb`, `notebooks/t10_cold.ipynb`, kèm SHA-256.
- Hướng dẫn ngắn: tạo Dataset **riêng tư**, gắn vào cả hai notebook, chọn CPU, bật Internet, **Save & Run All**, tải đầu ra về.
- Đầu ra của mỗi notebook: `t10_<nhóm>_result.json`, `t10_<nhóm>_checkpoint.zip`.

Gói không chứa token, `eval_suite`, D5, dữ liệu cá nhân hay ca để dành kèm điểm của chúng. **Dừng ở đây và chờ kết quả.**

## Bước 4. Đọc K1 và khóa ứng viên

Phân tích trên máy, không chạy simulator.

- Báo mỗi nhóm: điểm neo nào tốt nhất, CMA-ES cải thiện thêm bao nhiêu so với điểm neo đó, số ứng viên đã thử, tham số nào nằm sát giới hạn.
- Nhóm nào không giảm được ít nhất 0,3% so với v6 thì dùng hằng số v6 cho nhóm đó.
- Nếu cả hai nhóm đều dưới 0,3%, dừng và viết báo cáo.
- Nếu đã có điểm Kaggle của A (`v23a`) và C (`v23c`), ghi lại để so. **Nếu cả A và C đều không hơn v6, báo chủ dự án trước khi làm K2**, vì khi đó tập dò có thể không phản ánh Kaggle.

Khóa SHA-256 của mã và tham số trước khi sang K2.

## Bước 5. K2: xác nhận trên tòa để dành

Chấm ba bản trên 11 ca để dành, cùng 7 ngày và seed 73001: v6, `g01-02`, bản ghép đã khóa. Không sửa tham số sau khi xem điểm K2.

**Đạt khi đủ cả bốn điều kiện so với v6:**
1. Điểm trung bình giảm ít nhất 0,5%.
2. Không ca nào tăng quá 1%.
3. Phạt tiện nghi tăng không quá 35% phần năng lượng và carbon tiết kiệm, tính gộp.
4. Ít nhất 8/11 ca giảm điểm.

Nếu bản ghép đạt nhưng không tốt hơn `g01-02`, đề xuất dùng `g01-02` vì đơn giản hơn. Đóng gói xong K2 thì dừng và chờ kết quả như K1.

## Bước 6. Đóng gói bài nộp, chỉ khi K2 đạt

- Tạo `kaggle_submission/v24_regime_tuned.ipynb` từ `v6_rule.ipynb` cộng đúng lớp này.
- Phát lại quan sát đã lưu từ K2, gồm một ca ấm và một ca lạnh có đổi bộ: lệnh notebook khớp từng byte với policy.
- Ngoài thư viện chuẩn chỉ import `numpy` và `kaggle_evaluation`. Trung bình tối đa 8 ms/bước.
- Ghi nguồn: HBD của nmindui (Apache 2.0). Nếu dùng hằng số hoặc cách đổi bộ của une-vie-à-viber, ghi nguồn notebook đó và nhắc chủ dự án kiểm tra giấy phép.
- **Dừng và chờ chủ dự án nộp.** So với v6 (0.00941): ≤ 0.00939 là có lợi, 0.00940–0.00942 là hòa, ≥ 0.00943 là loại.

## Sản phẩm

- `reports/tracks/t10.md` và `reports/tracks/t10.json`. Mở đầu bằng kết luận: đi tiếp hay dừng, mức giảm trên tập dò và tập để dành, số ca.
- Bảng hằng số của v6, `g01-02`, bộ ấm, bộ lạnh.
- Nêu rõ giới hạn: nhóm lạnh chỉ dò trên **ba dải thời tiết**, hai trong ba dải đó lặp lại ở tập để dành với tòa khác, chỉ `minneapolis_3` là dải mới. `g01-02` từng được chọn trên tập T6 có chứa `building_1017` và `building_1011`, nên điểm của nó trên hai ca này không độc lập.
