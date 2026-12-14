# Prompt Codex T13: đo trần của trữ lạnh chọn theo phòng

> **Chưa giao.** Chỉ dùng sau khi chủ dự án chọn T13 trong `docs/research_gap_method.md`.

Bạn là kỹ sư điều khiển HVAC, làm theo kiểu đo trước, tối ưu sau. Repo ở `.` (Windows, PowerShell). Trả lời và viết báo cáo bằng tiếng Việt UTF-8.

Làm tới hết **Bước 3**, rồi dừng và giao notebook K1. Chỉ làm Bước 5 khi K1 qua cổng và chủ dự án đồng ý.

## Câu hỏi cần trả lời

Nếu ban đêm chỉ xả gió ngoài vào **những phòng sẽ cần làm lạnh hôm sau**, thay vì xả đồng loạt như T9, điểm có thể giảm tối đa bao nhiêu? Điểm càng thấp càng tốt. Nền là v6 (Kaggle 0.00941) và v23c (0.00936). Mục tiêu là giảm ít nhất 2% so với v23c.

**Bằng chứng hiện có:**
- T9 có trần 0,784% trên 72 đêm. Ở mức M3, atlanta_3 giảm 80 kWh điện lạnh nhưng tốn thêm 63 kWh quạt và 99 kWh gas.
- Nếu không tốn thêm gas và quạt chỉ ở mức tối thiểu, dữ liệu T9 cho trần lạc quan khoảng 2% ở M4 và 2,9% ở M5. **Khả năng T13 bị bác bỏ là cao.** Nhiệm vụ của bạn là đo đúng, không phải cứu phương pháp.
- Ý xả mạnh phòng ấm và để phòng khác ở sàn đã có trong arXiv 2611.33656. Trích dẫn, không gọi đó là phần mới của nhóm.

## Chạy ở đâu

**Mọi mô phỏng chạy trong notebook Kaggle CPU. Không chạy simulator trên máy này**, vì RAM không đủ. Trên máy chỉ viết mã, kiểm thử bằng dữ liệu giả, đóng gói và phân tích kết quả đã tải về.

## Đọc trước

- `docs/research_gap_method.md`, mục 1 và 5. File này có thể chưa commit, đọc tại checkout chính.
- `hvac/policies/v6_preflush/`, `hvac/policies/v1_modular/` (`policy.py`, `observer.py`, `schedule.py`, `dispatch.py`).
- Nhánh `track/t9`, commit `15e4c62`: `hvac/policies/v22_night_planner/policy.py`, `research/energy/{t9,t9_io,t9_session}.py`, `tools/build_t9_kaggle.py`, `notebooks/t9_k1.ipynb`, `tests/hvac/test_t9.py`, `reports/tracks/t9.md`. **Dùng lại cách fork, khôi phục RNG đối lưu của Numba, checkpoint và đóng gói.**
- Kết quả T9: `~\.codex\worktrees\t9\neurips-2026-smart-buildings-planning\experiments\energy\t9-kaggle\api-a6e136da\output-v2\`, chỉ đọc.
- `kaggle_submission/v23c_t6_g01_02.ipynb` ở checkout chính, SHA-256 `e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e`. Lấy mã điều khiển theo cách `research/t12/build.py` của worktree T12 đang làm, chỉ đọc.

## Quy tắc

- Làm trong worktree riêng, nhánh `track/t13` tạo từ `origin/main` mới nhất. Chỉ lấy từng file cần thiết từ nhánh khác, không gộp cả nhánh.
- Không sửa `starter-kit/`, `v1_modular/`, `v6_preflush/` hay file của track khác. Không ghi `hvac/versions.json`, `docs/VERSIONS.md`, `docs/FLOW.md`, `docs/experiments/flow.json`.
- Không ghi đè file chưa commit ở checkout chính.
- Không dừng tiến trình nào không do bạn tạo, kể cả T10 và T12.
- Không dùng seed 17321, D5 hay `eval_suite`. Vì vậy cấm minneapolis_1, 4, 7, 8. Không dùng minneapolis_5, 6 vì đã giữ cho D3 và D4.
- Policy chỉ dùng quan sát và metadata được cung cấp. Không giữ trạng thái giữa các kịch bản, không đọc thời tiết tương lai, không đối chiếu thời tiết với dữ liệu ngoài, không tái tạo lịch người.
- Không dùng `MarkerHBD`. Không dùng lỗ hổng tính gas của vòng 1.
- Không đọc hay in `kaggle_api.txt` hoặc `~/.codex/auth.json`. Không tự tải lên, chạy notebook hay nộp Kaggle.
- Không tải mã ngoài, không lấy hằng số của đội khác.
- **Hỏi trước khi commit hoặc push.**

## Bước 1. Luật chọn phòng

Tạo `research/energy/t13_policy.py`, kế thừa `V6Policy`. Không đăng ký phiên bản HVAC. Lớp có một biến chọn nhánh. `N0` phải đi đúng đường mã v6.

### Tải lạnh của phòng

`L_i` là tổng nhiệt làm mát **bằng máy lạnh** của phòng `i` trong ngày làm việc gần nhất, tính từ lệnh và bộ quan sát của policy. Không tính phần làm mát miễn phí bằng gió ngoài. Chưa có ngày làm việc nào thì `L_i = 0` và không trữ thêm ngoài v6.

### Quyết định mỗi bước, từng AHU

Chỉ xét từ 19:00 tới 06:00 trước ngày làm việc, khi tòa trống, v6 không sưởi và gió ngoài dưới `comfort[1] − OAT_UPPER_MARGIN_K`.

1. Phòng được chọn khi `L_i` còn lại lớn hơn 0, phòng ấm hơn nhiệt độ dừng và ấm hơn gió ngoài ít nhất 2 K.
2. Phòng được chọn mở damper tới giới hạn của nhánh. Phòng khác ở sàn 0,10. Áp suất 200 Pa, hồi gió 0, không sưởi, không máy lạnh. Giữ giới hạn 20 m³/s mỗi AHU như v6.
3. Giới hạn damper để phòng được chọn không xuống dưới nhiệt độ dừng ở bước kế tiếp.
4. Tính theo W điện tương đương:
   - **Lợi** = `η × nhiệt lấy từ phòng được chọn / COP`, không vượt phần `L_i` còn lại.
   - **Tốn** = công suất quạt của cả AHU, gồm cả gió vào phòng ở sàn.
   - **Rủi ro sưởi lại** = nhiệt lấy từ phòng dưới nhiệt độ dừng, chia cho `ELECTRIC_WEIGHT`.
5. Chỉ chạy khi lợi lớn hơn tổng hai khoản tốn. Một phòng lạnh không tự động dừng cả AHU.
6. Trừ `η × nhiệt đã trữ` vào `L_i` còn lại.

Khóa trước `η = 0,4` và nhiệt độ dừng 294,25 K. `η` là giả định nằm giữa hai ước tính từ T9: khoảng 0,33 ở atlanta_3 và 0,50 ở fairbanks_5, nếu chênh nhiệt trung bình là 5 K. **Không dò hai số này sau khi xem K1.**

Nếu các điều kiện trên không cho xả thì dùng kết quả của v6. Dữ liệu thiếu hoặc không hữu hạn cũng trở về v6, có đếm số lần.

### Các nhánh

| Nhánh | Nội dung | Dùng được khi nộp |
|---|---|---|
| `N0` | v6 | Có |
| `N1` | T9 mức M3, mã nguyên gốc | Có |
| `N2` | Luật chọn phòng, damper tối đa 0,35 | Có |
| `N3` | Luật chọn phòng, damper tối đa 1,0 | Có |
| `N4` | `N3`, thêm trữ trong giờ làm | Có |
| `N5` | Damper 1,0, dừng ở 293,0 K, `η = 1,0`, `L_i` là tải lạnh **thật của hôm sau** lấy từ nhánh N0 | **Không, chỉ đo trần** |

**Trữ giờ làm của `N4`:** từ 06:00 tới 16:00, chỉ khi v6 đang chạy AHU, AHU không sưởi và gió ngoài mát hơn phòng ít nhất 3 K. Tăng damper của phòng còn `L_i` để hạ phòng tối đa tới 295,2 K bằng gió ngoài, không tăng công suất máy lạnh. Giữ mọi phòng trong dải tiện nghi theo mô hình một bước. Áp dụng phép so lợi và tốn ở trên. Nếu không thỏa thì dùng lệnh v6.

## Bước 2. Kiểm thử trên máy, không chạy simulator

- `N0` khớp từng byte lệnh với v6 trên quan sát giả qua ít nhất 2.016 bước.
- `N1` khớp từng byte với `V22Policy` mức M3.
- Phòng lạnh không chặn phòng ấm. Không phòng nào được chọn thì AHU theo v6.
- `reset()` xóa hết `L_i` và trạng thái trữ.
- Nhánh N5 là nhánh duy nhất nhận dữ liệu hôm sau. Có kiểm thử chứng minh N2–N4 không đọc được dữ liệu này.
- Lệnh nằm trong action spec.

## Bước 3. Notebook K1: đo trần

### Ca

Seed 72001, 2.592 bước, sáu đêm như T9 (`STARTS = 156 + 288 × (0, 1, 2, 3, 4, 7)`).

| Tòa | Ca chạy |
|---|---|
| `building_train_1` | atlanta_2, denver_7 |
| `building_train_2` | atlanta_3 |
| `building_train_5` | denver_3, fairbanks_5, phoenix_1 |
| `building_train_7` | denver_5, phoenix_3 |

Bốn ca T9 còn lại là atlanta_8, denver_8, fairbanks_7 và singapore_1. M3 không đổi điểm ở cả bốn. Không chạy lại, gán Δ bằng 0, nhưng **vẫn giữ điểm M0 của chúng trong mẫu số 72 đêm**. Không dùng số 0 này để nói ca lạnh an toàn; K2 mới kiểm tra điều đó.

### Cách chạy

1. Quỹ đạo chính là v6. Lúc 19:00 mỗi đêm, fork N0 và chạy trước để lấy tải lạnh từng phòng của hôm sau, rồi fork N1–N5 từ cùng trạng thái. Có thể lấy N0 từ quỹ đạo chính nếu vẫn giữ được trạng thái lúc 19:00 cho các nhánh sau.
2. N1, N2, N3, N5 can thiệp trong 132 bước đầu. N4 can thiệp tới bước 252 (16:00). Sau đó mọi nhánh trở về v6 tới hết 420 bước.
3. Chạy riêng v23c vòng kín đủ 2.592 bước trên cùng tám ca và seed. Đây là đối chứng, không fork từ v23c.
4. Dùng số luồng bằng 1 cho Numba, OpenMP, OpenBLAS và MKL. Số ca song song là số nhỏ hơn giữa số CPU và RAM trống chia 3 GB.
5. Lưu checkpoint sau mỗi đêm, giới hạn phiên 8 giờ, chạy tiếp được.

Khối lượng khoảng 142.000 bước nếu N0 lấy từ quỹ đạo chính. Ước tính 4–11 giờ CPU trước khi chia song song.

### Kiểm tra bắt buộc

- Chạy thử 4 bước.
- N0 khớp từng byte lệnh với v6 qua 576 bước trên `building_train_8/denver_6`. Chỉ đối chiếu lệnh, không ghi hay xem điểm.
- Fork N0 khớp quỹ đạo chính về lệnh, điểm và `occupancy_sha` trong 420 bước.
- N0 và N1 tái lập `score_288` của M0 và M3 trong `t9_nights.csv`, sai số tương đối tối đa 1e-6. Nếu lệch thì dừng và báo nguyên nhân, không nối số với T9.
- `occupancy_sha` trùng nhau ở mọi nhánh trong một đêm, và trùng giữa v6 và v23c trên cùng ca.

### Dữ liệu cần lưu

- Mỗi nhánh mỗi đêm: điểm, tiện nghi, năng lượng, carbon, điện quạt, điện lạnh, gas; tách 288 bước đầu, 132 bước hồi phục và cả 420 bước.
- Mỗi phòng: `L_i` dự báo, tải lạnh thật hôm sau, nhiệt đã trữ, nhiệt độ thấp nhất trước 06:00, số bước được chọn.
- Đầu ra: `t13_k1_result.json`, `t13_nights.csv`, `t13_rooms.npz`, `t13_k1_checkpoint.zip`.

**Đóng gói xong thì dừng.** Giao gói nguồn, notebook, SHA-256 và hướng dẫn ngắn: tạo Dataset **riêng tư**, gắn vào notebook, chọn CPU, bật Internet, **Save & Run All**, tải đầu ra về.

## Bước 4. Đọc K1

Tính Δ của 288 bước đầu, mẫu số là tổng điểm N0 của đủ 72 đêm T9. Báo:

1. **Trần:** mỗi đêm chọn nhánh tốt nhất trong N0–N5.
2. **Luật tốt nhất:** một nhánh trong N2–N4 cho mọi đêm.
3. Đóng góp của từng ca, và kết quả khi bỏ fairbanks_5. Ca này chiếm 64,4% trần của T9.
4. Quạt, điện lạnh, gas và tiện nghi của từng nhánh so với N0.
5. Độ chính xác của `L_i` so với tải thật hôm sau.
6. Điểm vòng kín v23c so với v6 trên tám ca.
7. Δ của 420 bước. Nếu đoạn hồi phục làm mất quá một nửa lợi của 24 giờ đầu thì coi như không qua.

| Trần trên 72 đêm | Việc tiếp theo |
|---|---|
| Dưới 1% | Dừng. Kết luận bác bỏ T13 |
| Từ 1% tới dưới 2% | Dừng. Không đủ cho mục tiêu, báo chủ dự án |
| Từ 2%, luật tốt nhất lấy dưới một nửa trần | Dừng. Phần lợi cần biết trước tương lai |
| Từ 2%, luật tốt nhất lấy ít nhất một nửa trần | Xin chủ dự án đồng ý làm K2 |

Trần đo từng đêm rẽ từ v6 và chỉ trong các nhánh đã thử. Không thêm nhánh, đổi ngưỡng hay bỏ ca sau khi xem kết quả.

## Bước 5. K2: xác nhận vòng kín, chỉ khi được đồng ý

Khóa mã và SHA-256 của luật tốt nhất trước khi chạy. Ghép cùng luật đó lên v6 và v23c.

**Bốn policy:** v6, v23c, v6+T13, v23c+T13. Seed người 72001, 8.640 bước, cùng lịch người trong mỗi ca.

**Tập xác nhận, không trùng tòa với K1:**
- `building_train_4`: atlanta_5, denver_2, fairbanks_4, phoenix_8, singapore_3
- `building_train_8`: atlanta_1, denver_6, fairbanks_8, phoenix_4
- Kịch bản T6 đã sinh: `building_1003/minneapolis_2`, `building_1009/minneapolis_3`. Đối chiếu SHA-256 với `reports/tracks/t6_synthetic_manifest.json` của nhánh `track/t6-kaggle`.

Ghi rõ rằng vài ca này từng được track khác dùng (ví dụ T5 đã chấm fairbanks_8, T10 để dành hai ca Minneapolis), nhưng T13 chưa chọn tham số trên chúng.

Trước khi chạy, khóa danh sách nhóm sưởi và nhóm lạnh theo tỷ trọng gas và điện lạnh của **v6**, ngưỡng gas 50%. Báo kết quả từng nhóm và trung bình đều hai nhóm, bên cạnh trung bình đều mọi ca.

**Đạt khi đủ cả bốn điều kiện, so v23c+T13 với v23c:**
1. Điểm trung bình mọi ca giảm ít nhất 2%.
2. Không ca nào tăng quá 0,5%.
3. Nhóm sưởi không tăng quá 0,2%.
4. Tiện nghi tăng không quá 25% phần tiết kiệm năng lượng và carbon.

Giảm dưới 0,5% thì dừng. Giảm từ 0,5% tới dưới 2% thì báo là **chưa đạt mục tiêu** và để chủ dự án quyết định. Không sửa tham số sau khi xem K2.

Đo thời gian mỗi bước của v23c+T13: trung bình tối đa 8 ms, không có bước dùng dự phòng do lỗi. Không tạo bài nộp và không nộp Kaggle trong T13.

## Sản phẩm

- `reports/tracks/t13.md` và `reports/tracks/t13.json`. Mở đầu bằng kết luận: bác bỏ, dừng, hay đi tiếp; trần; mức luật nhân quả đạt được; số đêm và số ca.
- Một bảng so T9-M3 với luật chọn phòng: điện lạnh, quạt, gas, điểm.
- Nói rõ phần chưa kiểm được: K1 không có Minneapolis, chỉ một seed người, và chưa biết tỷ trọng khí hậu của tập ẩn.
- Mọi con số kèm file nguồn.
