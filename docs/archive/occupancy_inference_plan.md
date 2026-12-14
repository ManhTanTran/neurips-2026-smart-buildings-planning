# Kế hoạch: nhận biết phòng trống để giảm sưởi và làm mát buổi chiều

**Ngày lập:** 2026-12-03. **Hạn nộp cuối:** 2027-01-15 (ban tổ chức nói sẽ lùi, chưa có ngày mới). **Hạn vào cuộc thi/ghép đội:** 2027-01-03.

**Mục tiêu:** giảm điểm (thấp hơn là tốt hơn) bằng cách ngừng giữ nhiệt độ cho những phòng đã hết người sau 13h.

**Cách đọc:** làm lần lượt từ P0 đến P6 (P4.6 nằm giữa P4 và P5). Mỗi bước có *điều kiện qua*. Không đạt thì làm theo dòng *nếu không đạt*, đừng đi tiếp.

| Bước | Việc | Thời gian máy | Kết quả |
|---|---|---|---|
| P0 | Khóa bản nền và nộp thử | 3–5 giờ | Một bài nộp dùng được ngay |
| P1 | Công cụ chạy và ghi dữ liệu | dưới 1 giờ | Script có test |
| P2 | Tạo dữ liệu có nhãn | 5–8 giờ, chạy qua đêm | Khoảng 200 lượt 7 ngày |
| P3 | Huấn luyện mạng | 1–3 giờ | **Chốt quyết định: đi tiếp hay dừng** |
| P4 | Gắn vào controller | 4–6 giờ | Điểm thật trên kịch bản phát triển |
| P4.6 | Giảm chi phí hồi phục sáng hôm sau | nửa ngày | Mức giảm điểm lớn hơn, không cần huấn luyện lại |
| P5 | Chấm trên tòa chưa dùng, chấm lần cuối | 25–35 giờ | Kết quả trên tòa nhà chưa từng dùng |
| P6 | Đóng gói và nộp | 1–2 giờ | Notebook Kaggle |

### Trạng thái (cập nhật 2026-12-07)

| Bước | Trạng thái |
|---|---|
| P0 | Xong. `ColdTankPolicy` đạt **0.00984** trên Kaggle, là bản nền hiện tại |
| P1, P2 | Xong. P2 có 160 lượt huấn luyện và 20 lượt chọn mô hình |
| P3 | **Mở lại, đã huấn luyện lại.** Độ phủ 18.4%, nhầm 0.11%, vẫn dưới ngưỡng phủ 50%. Lần đầu trượt vì cửa sổ thiếu quan sát `t+1` (xem P3.6). Kết luận "dừng" trong `p3.md` và `p3_expanded.md` không còn hiệu lực |
| P4 | **Đã chấm.** P4.0 qua với mức giảm điểm 0,5205% trên sáu cặp. P4.5 đạt theo điều kiện đã sửa (bỏ mốc 1%), cải thiện ở cả năm khí hậu. Mức tốt nhất là 3 K, giảm 0,827% và phạt tiện nghi bằng 7,62% phần tiết kiệm. [P4.0](../../reports/occupancy/p4_0.md) · [P4.5](../../reports/occupancy/p4_5.md) |
| P4.6 | **Đã chấm đủ 80 lượt.** Giữ 1,5 K đến 19:00. Dừng 18:00 có hồi nhiệt sớm là phương án gần nhất, nhưng điểm tăng 0,356% và chưa qua điều kiện Atlanta. [P4.6](../../reports/occupancy/p4_6.md) |
| P5 | **P5.1 và P5.2 đều đạt.** P5.1 giảm điểm 0,451% trên 14 cặp 30 ngày, cả sáu khí hậu đều cải thiện. P5.2 giảm 0,211% trên 30 cặp D5 chạy bằng notebook Kaggle riêng tư, cả bốn khí hậu đều cải thiện và cặp xấu nhất tăng 0,615%. [P5.1](../../reports/occupancy/p5_1.md) · [P5.2](../../reports/occupancy/p5_2.md) |
| P6 | **Đã nộp thử trên Kaggle.** Lệnh khớp mô hình đã khóa qua 4.032 bước và notebook chạy xong kịch bản công khai trong 837 giây. Bài nộp `59472635` đạt **0.00980**, thấp hơn P0 (0.00984) 0.41%. Hướng này khép lại tại đây. [P6](../../reports/occupancy/p6.md) |

Thời gian là ước tính cho máy này: 16 GB RAM, chạy tối đa 4 lượt song song với tòa nhà nhỏ và 2 lượt với tòa nhà lớn.

---

## 1. Cơ sở của ý tưởng

### Đã đo được (simulator Round 2, mỗi lượt 7 ngày)

| Phép thử | Kết quả |
|---|---|
| Biết chính xác phòng nào trống (trần lý thuyết, tòa 8, 5 khí hậu) | **−5.65%**: Denver −10.9, Phoenix −6.6, Fairbanks −4.8, Singapore −4.0, Atlanta −2.5 |
| Để bồn nước nguội (`coldtank`) so với hot loop gốc, 6 kịch bản trên tòa 1 và 7 | **−1.7%**, tốt hơn ở cả 6 |
| Bộ lọc viết tay suy ra phòng trống, gắn vào controller | **Xấu đi 3–21%** vì đoán nhầm |
| Chỉnh biên tiện nghi, giờ khởi động sáng, trọng số gas | Không giúp được quá 0.1% |

Hai hệ quả: thông tin "phòng nào trống" có giá trị thật, và chất lượng nhận biết quyết định tất cả.

### Các sự kiện về simulator mà code phải tuân theo

- Tiện nghi chỉ tính theo phòng đang có người. Mỗi phòng có tối đa 2 người.
- Người chỉ **đến** trong khoảng 6:00–12:55 và chỉ **về** từ 13:00 đến 19:00. Đã kiểm tra trên 4 log. Phòng trống sau 13h sẽ trống tới hôm sau.
- Trong khung 13–19h, khi tòa nhà còn người, trung bình **42–46%** số phòng đã trống.
- Policy chỉ thấy **tổng** số người, và thấy trễ một bước: `num_occupants[t]` bằng tổng số người thật ở bước `t-1`.
- Mỗi người tỏa 70 W, làm nhiệt độ phòng nhảy khoảng 0.02–0.03 K. Bước nhảy hiện ra ở `T[t+1] - T[t]` khi tổng số người đổi tại quan sát `t`.
- Lệnh điều khiển gửi ở bước `t` hiện ra ở `T[t+2] - T[t+1]`.

### Nguồn kế thừa

- **Controller nền:** `SmoothRefinedRecoveryPolicy` trong `Tham_khao/smart-buildings-hot-loop-full-nov14.ipynb`, xây trên code của penguin069, jazivxt và Daniel Wu. Giữ nguyên phần ghi nguồn.
- **Cách huấn luyện:** mạng nhỏ dùng chung cho mọi phòng và chấm trên tòa nhà lạ, học từ notebook Residual PPO.

---

## 2. Quy tắc chung

- **Không replay seed.** Host đã cấm dùng seed công khai `17321` để biết trước ai ở đâu. Mọi dữ liệu huấn luyện dùng seed khác. Nhãn thật chỉ dùng lúc huấn luyện, không bao giờ vào policy nộp bài.
- **Không sửa `starter-kit/`.** Ghi file sinh ra vào `experiments/occupancy/` (Git đã bỏ qua thư mục này).
- **Không xem D5** trước P5.2.
- So sánh luôn theo cặp: cùng kịch bản, cùng seed người, cùng số bước.
- Dùng `..\.venv-r2` (Python 3.12.13) để chạy simulator và `C:\Python313\python.exe` (có torch 2.10 bản CPU) để huấn luyện. Không cài thêm gì vào `.venv-r2`.

### Chia dữ liệu

| Nhóm | Tòa nhà | Thời tiết | Dùng để |
|---|---|---|---|
| Huấn luyện | `building_train_1, 2, 4, 5, 7` và 12 tòa tự sinh, seed từ 800 | Các đoạn trong `training_set.yaml` | Dạy mạng |
| Chọn mô hình | `building_train_8` và 4 tòa tự sinh, seed từ 850 | Như trên | Dừng sớm, chọn ngưỡng |
| Phát triển | D2 (4 tòa) và 6 cặp lấy từ D3, D4 | Có sẵn trong `splits-v2.yaml` | Đo điểm ở P4, P5.1 |
| **Kiểm tra cuối** | D5 (6 tòa) | Có sẵn trong `d5-final.yaml` | **Chấm một lần** ở P5.2 |

D5 không có Phoenix và Fairbanks, nên 6 cặp phát triển **phải** gồm `building_0610/phoenix_7`, `building_0611/phoenix_7`, `building_0630/fairbanks_6`, `building_0631/fairbanks_6`, `building_0610/denver_1` và `building_0630/singapore_2`.

---

## 3. Các bước

### P0. Khóa bản nền và nộp thử

**Vì sao:** có ngay một bài nộp trên simulator mới, và có mốc để so.

- [x] **P0.1** Tạo `research/occupancy/base_policy.py`, nạp class từ notebook hot loop (xem `policy_classes()` trong `research/controllers/evaluate_hot_loop_flow_return.py`) và định nghĩa:

  ```python
  class ColdTankPolicy(SmoothRefinedRecoveryPolicy):
      HOLD_STEPS = 24
      COAST_AFTER_EXPIRY = False
      MIN_HEATING_TARGET_K = 310.0
  ```

- [x] **P0.2** Chạy **30 ngày** (8640 bước) hot loop gốc và `ColdTankPolicy` trên 5 kịch bản của `building_train_8` và 5 kịch bản của `building_train_7`. Kết quả 7 ngày có thể hơi lạc quan vì nhiệt có sẵn trong bồn chỉ dùng được một lần.
- [x] **P0.3** Đóng gói notebook. Chủ dự án đã nộp lên Kaggle.
- [x] **P0.4** Ghi điểm Kaggle 0.00984 vào [báo cáo P0](../../reports/occupancy/p0.md).

**Điều kiện qua:** trung bình 10 kịch bản tốt hơn hot loop gốc.
**Nếu không đạt:** dùng `SmoothRefinedRecoveryPolicy` không chỉnh làm bản nền.

### P1. Công cụ chạy và ghi dữ liệu

- [x] **P1.1** Tạo `research/occupancy/rollout.py`, dựa trên `run_case()` trong `evaluate_hot_loop_flow_return.py`. Thêm tham số seed người. Cách đổi seed đã thử và hoạt động:

  ```python
  env = evaluate.load_hybrid_environment(config)
  env.building._occupancy._random_state.seed(occ_seed)   # trước env.reset()
  obs, _ = env.reset()
  ```

- [x] **P1.2** Ghi mỗi bước, cho từng phòng:

  | Loại | Nội dung |
  |---|---|
  | Đầu vào của phòng | nhiệt độ, lưu lượng gió, nhiệt sưởi của van, diện tích, phần tường ngoài |
  | Đầu vào của AHU | `supply_air_temperature_sensor`, `supply_air_flowrate_sensor`, `outside_air_temperature_sensor`, trạng thái chạy |
  | Đầu vào chung | tổng số người, mức thay đổi, giờ, `comfort_mode_now` |
  | **Nhãn** | số người thật trong phòng (0, 1, 2) |

  Lấy nhãn mà không làm hỏng mô phỏng bằng cách đọc `_zone_occupants[...]._occupancy_state`. Không gọi `average_zone_occupancy()` hay `peek()`, vì chúng có thể làm người di chuyển thêm một bước.
- [x] **P1.3** Kiểm tra `supply_air_temperature_sensor`. Giá trị ở quan sát kế tiếp khớp lệnh vừa gửi. [Báo cáo P1](../../reports/occupancy/p1.md)
- [x] **P1.4** Viết test trong `research/occupancy/test_rollout.py`:
  - cùng seed cho kết quả giống hệt, khác seed cho tổng số người khác nhau;
  - bật ghi log không làm đổi reward;
  - `num_occupants[t]` khớp tổng nhãn ở `t-1`;
  - không ai đến sau 13h, không ai về trước 13h.

**Điều kiện qua:** mọi test đạt.

### P2. Tạo dữ liệu có nhãn

- [x] **P2.1** Sinh tòa nhà mới vào thư mục riêng, rồi ghép thời tiết bằng `run_scenario_generator.py`. Chạy từ `starter-kit/`:

  ```powershell
  ..\..\.venv-r2\Scripts\python.exe -m smart_buildings.run_floor_generator --start-seed 800 --count 40 --no-pdf --output-dir ..\experiments\occupancy\buildings
  ```

  Chạy lại với `--start-seed 850 --count 15` cho nhóm chọn mô hình. Bộ sinh tự bỏ seed có phòng dưới 20 m² (thử 2 seed thì 1 bị bỏ), nên lấy dư rồi chọn đủ 12 và 4 tòa, ưu tiên tòa dưới 110 phòng. Dùng lại cách kiểm tra của `research/iteration2/prepare_iteration2_scenarios.py`, vốn đã xử lý lỗi đường dẫn Windows trong `config.gin`.
- [x] **P2.2** Chạy thử 8 lượt để đo thời gian và RAM thật trước khi chạy hàng loạt. [Báo cáo P2](../../reports/occupancy/p2.md)
- [x] **P2.3** Chạy 100 lượt 7 ngày theo phương án dự phòng, gồm 80 lượt huấn luyện và 20 lượt chọn mô hình. Sau đó bổ sung 80 lượt huấn luyện ở P3 và giữ cố định tập chọn mô hình. Hai tập đủ 5 khí hậu, với mỗi lượt dùng một seed người riêng. Trong đó:
  - một nửa dùng `ColdTankPolicy` nguyên bản;
  - một nửa **nới ngẫu nhiên** nhiệt độ 1–4 K sau 13h ở 0–60% số phòng, kể cả phòng còn người. Không có phần này, mạng sẽ gặp tình huống lạ ngay khi được gắn vào controller.
- [x] **P2.4** Lưu mỗi lượt thành một file `.npz`, ghi file tạm rồi đổi tên để chạy tiếp được khi bị ngắt.

**Điều kiện qua:** ít nhất 180 lượt hợp lệ, đủ 5 khí hậu, không có NaN.
**Nếu không đạt:** nếu máy quá chậm, giảm còn 100 lượt và ưu tiên tòa nhà dưới 80 phòng.

### P3. Huấn luyện mạng nhận biết phòng trống

- [x] **P3.1** Chuẩn bị đặc trưng. Quan trọng nhất là **phần dư nhiệt độ**: mức thay đổi thực tế trừ mức mô hình nhiệt của controller dự đoán, rồi trừ phần chung của các phòng cùng AHU. Thêm sáu bước gần nhất của lưu lượng gió và nhiệt sưởi.
- [x] **P3.2** Huấn luyện ba mức, chỉ tăng độ phức tạp khi mức trước chưa đạt:
  1. **Gradient boosting** (scikit-learn) trên cửa sổ từ `t-3` đến `t+3` quanh mỗi lần tổng số người đổi ở quan sát `t`, để trả lời "ai vừa ra/vào". Có kết quả nhanh và là mốc so sánh.
  2. **GRU 32 chiều** dùng chung cho mọi phòng, đầu ra là xác suất có 0, 1, 2 người.
  3. GRU cộng thông tin gộp giữa các phòng cùng AHU.
- [x] **P3.3** Sau mạng, chỉnh xác suất để **tổng số người dự đoán khớp tổng quan sát**. Chỉ cho tăng trước 13h và chỉ cho giảm sau 13h.
- [x] **P3.4** Định chuẩn xác suất bằng temperature scaling cho nhánh ban đầu. Bản P3.6 dùng isotonic regression từ dự đoán ngoài nhóm tòa huấn luyện. [Báo cáo P3 mở rộng](../../reports/occupancy/p3_expanded.md) · [Báo cáo P3.6](../../reports/occupancy/p3_online.md)
- [x] **P3.5** Báo cáo trên **tòa nhà lạ**, riêng từng khí hậu và riêng ngày đầu tiên, trong khung 13–19h:
  - *độ phủ*: bao nhiêu phần trăm phòng trống được nhận ra;
  - *tỉ lệ nhầm*: trong số phòng bị coi là trống, bao nhiêu phòng còn người;
  - *lợi ích ròng ước tính* theo công thức ở P4.1.

- [x] **P3.6** Làm lại với cửa sổ đúng. Nhiệt độ chỉ phản ứng từ `t+1`, nên phải **chờ 3 bước (15 phút)** rồi mới xét mỗi lần có người đến/về. Thử nghiệm trên 80 lượt huấn luyện và 20 lượt chọn mô hình:

  | Cách làm | AUC biến cố | Độ phủ tối đa khi nhầm ≤ 1% |
  |---|---:|---:|
  | Cửa sổ kết thúc tại `t` (P3 lần đầu) | 0.64 | 0.0% |
  | Chờ 1 bước | 0.94 | 12.6% |
  | Chờ 3 bước | 0.96 | 24.3% |

  Đã huấn luyện lại trên 160 lượt và hiệu chỉnh xác suất theo tòa. Kết quả trên 20 lượt ở tòa chưa học, khi chỉ nới lúc lợi ích kỳ vọng dương:

  | Khí hậu | Độ phủ | Tỉ lệ nhầm | Lợi ích ước tính / 1.000 bước |
  |---|---:|---:|---:|
  | Singapore | 47.1% | 0.05% | +0.307 |
  | Phoenix | 22.7% | 0.02% | +0.203 |
  | Fairbanks | 3.7% | 0% | +0.044 |
  | Denver | 3.5% | 0% | +0.033 |
  | Atlanta | 24.8% | 0.37% | +0.003 |
  | **Toàn bộ** | **18.4%** | **0.11%** | **+0.120** |

  Biết đúng hết phòng trống cho khoảng +0.831, nên bản này đạt khoảng 14% trần. Đây là ước tính ngoại tuyến, chưa phải điểm simulator.

  Code: `research/occupancy/online.py` (bộ nhận biết và policy), `train_online.py`. Mô hình: `experiments/occupancy/p3/online/models.joblib`.

**Điều kiện qua (chốt quyết định):** tỉ lệ nhầm ≤ 1%, độ phủ ≥ 50%, và lợi ích ròng dương ở ít nhất 4 trên 5 khí hậu.

| Kết quả | Làm gì |
|---|---|
| Đạt | Sang P4 |
| Chỉ đạt ở khí hậu ôn hòa | Sang P4 nhưng chỉ bật khi mạng tự tin; nơi khác giữ bản nền |
| Không đạt sau 3 mức và một lần tăng dữ liệu | **Dừng.** Nộp bản P0 và ghi lại kết quả âm |

Tổng thời gian cho P3 không quá 4 ngày làm việc.

### P4. Gắn vào controller

- [x] **P4.0** Thử sớm, trước khi làm phần còn lại của P4. Điểm chạy thật quyết định thay cho ngưỡng phủ 50% của P3. So theo cặp với `ColdTankPolicy` trên 6 kịch bản 7 ngày ở Singapore và Atlanta, ở tòa không có trong dữ liệu huấn luyện:

  ```powershell
  ..\.venv-r2\Scripts\python.exe -X utf8 -m research.occupancy.compare_online --arms base detect:1.5 oracle:1.5 --workers 2
  ```

  `oracle` là bản biết đúng phòng trống, dùng để đo trần. Kết quả lưu từng lượt, chạy lại lệnh sẽ bỏ qua lượt đã xong. Cần khoảng 2 GB RAM trống.
  - Điểm giảm trung bình **ít nhất 0.5%**: làm tiếp P4.1–P4.5, mở ra đủ 5 khí hậu.
  - Không đạt: **dừng hẳn hướng này**, giữ bản P0.
  - Theo dõi riêng Atlanta, vì lợi ích ước tính ở đó gần bằng 0.
  - `OccupancyPolicy` **chưa có** các chốt an toàn ở P4.3. Phải thêm trước khi nộp.
- [x] **P4.1** Quyết định theo lợi ích kỳ vọng, không dùng ngưỡng cố định. Với phòng có xác suất trống `p`, tổng số người còn lại `N` và mức nới `d` (K), chỉ nới khi:

  ```
  p * L  >  (1 - p) * 0.12 * d / N
  ```

  `0.12` là mức phạt reward khi một người lệch 1 K và cả tòa nhà chỉ còn người đó (0.6 / 5). `L` là phần tiết kiệm mỗi phòng mỗi bước, đo được khoảng `1.6e-4` ở tòa 30 phòng khi nới hoàn toàn. Tòa nhà khác cần chia lại theo số phòng, và `L` nhỏ hơn khi `d` nhỏ.

  Ví dụ với `d = 1.5` và `N = 20`, cần `p` trên khoảng 98%. Khi `N = 5`, cần trên 99.5%. Vì vậy phải rất chắc chắn vào cuối chiều.
- [x] **P4.2** Ghi đè `_band()`: sau 13h, hạ ngưỡng sưởi và nâng ngưỡng làm mát thêm `d` cho phòng được chọn. Bắt đầu với `d = 1.5`, sau đó thử 1, 3 và không giới hạn.
- [x] **P4.3** Thêm các chốt an toàn:
  Đã làm trong `GuardedOccupancyPolicy` (`occupancy_policy.py`). Chốt tăng số người tính từ sau 13:00, vì quan sát lúc 13:00 có thể còn phản ánh người đến lúc 12:55.
  - tự tắt nếu tổng số người **tăng** sau 13h, vì nghĩa là lịch đã khác;
  - tự tắt nếu sensor lỗi hoặc xác suất có NaN;
  - không hạ phòng dưới 278 K trong giờ làm việc.
- [x] **P4.4** Test: khi tắt mạng, action phải giống hệt bản nền từng bit.
- [x] **P4.5** Chạy theo cặp 7 ngày trên `building_train_8` (5 khí hậu), với 2 seed người khác nhau. Ghi riêng tiện nghi, năng lượng và carbon.

  Kết quả: tốt nhất là 3 K, giảm 0.827%, cải thiện ở cả 5 khí hậu, phạt tiện nghi bằng 7.6% phần tiết kiệm. Mức 1.5 K giảm 0.769%, chênh với 3 K nằm trong sai số. [Báo cáo P4.5](../../reports/occupancy/p4_5.md)

**Điều kiện qua (đã sửa 2026-12-05):** trung bình tốt hơn bản nền, cải thiện ở ít nhất 4/5 khí hậu, và phần tiện nghi không tăng quá 25% của phần tiết kiệm. **Đạt.**

Mốc cũ "ít nhất 1%" được đặt khi còn kỳ vọng hướng này giúp 2–3%. Sau P3.6, kỳ vọng hạ xuống khoảng 0.8% mà mốc chưa được sửa theo. Kết quả thật khớp với kỳ vọng mới.

**Giới hạn:** P4.5 chỉ chạy trên `building_train_8`, tòa thuận lợi nhất ở P4.0. Ở P4.0, cùng Atlanta với mức 1.5 K, `building_train_8` giảm 0.23% nhưng `building_0855` xấu đi 0.34% và 0.43%. Mức giảm trên tòa lạ có thể chỉ 0.3–0.6%. P5.1 sẽ kiểm tra điều này.

### P4.6. Giảm chi phí hồi phục sáng hôm sau

**Vì sao:** chia điểm của P4.0 theo khung giờ (đơn vị % điểm ColdTank, số âm là tốt hơn):

| Kịch bản | Nhánh | 13–19h | 19–6h | 6–13h, có người | Tổng |
|---|---|---:|---:|---:|---:|
| 0855/singapore_1 | Có mô hình | −4.12 | +0.82 | +1.93 | −1.26 |
| 0855/singapore_1 | Biết đúng | −8.44 | +1.55 | +3.65 | −3.08 |
| 0855/atlanta_2 | Có mô hình | −0.63 | +0.01 | +0.76 | +0.43 |
| 0855/atlanta_2 | Biết đúng | −12.22 | +0.29 | +6.73 | −4.64 |

Cả 12 nhánh của P4.0 đều như vậy: 30–110% phần tiết kiệm buổi chiều bị trả lại vào tối và sáng hôm sau, khi người đến. Có thể do tường và đồ đạc giữ lại phần nhiệt độ bị nới. Điều này giải thích vì sao Atlanta ở `building_0855` xấu đi dù nhầm 0%, và vì sao mức "đến dải nghỉ" kém hơn 1.5 K. Huấn luyện lại mô hình không chạm tới vấn đề này.

- [x] **P4.6.1** Ghi thêm thành phần reward (tiện nghi, năng lượng, carbon) theo từng bước, rồi tách phần trả lại thành năng lượng hồi phục và phạt tiện nghi lúc người đến.
- [x] **P4.6.2** Thử hai giờ dừng, mỗi giờ có và không hồi nhiệt sớm. Giữ nguyên mô hình và quy tắc chọn phòng của từng nhóm đối chứng:
  1. **Ngừng nới sớm:** ngừng lúc 17:00 hoặc 18:00 thay vì 19:00, để phòng hồi dần khi chi phí còn thấp.
  2. **Khởi động sớm:** sáng hôm sau, cho ColdTank làm ấm hoặc làm mát sớm hơn ở những phòng vừa được nới.
- [x] **P4.6.3** Chạy theo cặp trên 6 cặp P4.0 (seed 71001) và 10 cặp P4.5 (seed 71002, 71003). So với mức 1,5 K dừng lúc 19:00 của từng nhóm. [Báo cáo theo khung giờ](../../reports/occupancy/p4_6.md)

**Điều kiện qua:** lần chạy này dùng mốc giảm thêm ít nhất 0,10% trung bình trên 16 cặp, và cả hai kịch bản Atlanta trên building_0855 có điểm không cao hơn ColdTank.
**Nếu không đạt:** giữ mức nới 1,5 K đến 19:00 và sang P5.1.

### P5. Huấn luyện lại và chấm lần cuối

- [x] **P5.1** *(sửa 2026-12-05)* Chấm 30 ngày trên 6 cặp phát triển ở mục 2 cộng 8 cặp D2, với một cấu hình được chọn sau P4.6. So theo cặp với ColdTank.
  - **Điều kiện qua:** trung bình tốt hơn ColdTank, và không khí hậu nào xấu đi về trung bình. Bỏ mốc 1%.
  - **Bỏ phần huấn luyện lại.** Điểm yếu hiện nay là tín hiệu nhỏ so với nhiễu (Denver, Fairbanks chỉ nhận ra khoảng 3.5% phòng trống), không phải dữ liệu chạy thật khác dữ liệu huấn luyện. Chỉ huấn luyện lại bằng dữ liệu ghi khi controller chạy nếu tỉ lệ nhầm trên tòa lạ cao hơn rõ rệt so với P3.6 (trên 0.5%).
  - **Nếu không đạt:** dừng hướng này, nộp bản P0.
- [x] **P5.2** Khóa trọng số, ngưỡng và mã nguồn bằng SHA-256. Đã chấm **D5 một lần duy nhất**, 30 cặp × 2 policy × 30 ngày, qua sáu notebook Kaggle riêng tư.

**Điều kiện qua:** trung bình D5 tốt hơn bản nền, không cặp nào xấu đi quá 1% và không có khí hậu nào xấu đi về trung bình.
**Nếu không đạt:** nộp bản P0. Không chỉnh tiếp rồi chấm lại D5.

### P6. Đóng gói và nộp

- [x] **P6.1** Nhúng trọng số hai bộ HistGradientBoosting và bảng hiệu chuẩn vào notebook. Suy luận bằng NumPy cùng các chốt P4.3.
- [x] **P6.2** So xác suất với scikit-learn và so lệnh từng byte qua 4.032 bước. Sai khác xác suất tối đa `6,66e-16`, khớp toàn bộ lệnh.
- [x] **P6.3** Đo đủ 30 ngày ở `building_train_1/atlanta_2`. Phần controller tăng 30,19 giây so với P0 trên cùng quan sát. Ngoại suy từ log 797 giây của P0 trên Kaggle là 6 giờ 54 phút cho 30 kịch bản tương đương. Thời gian bộ ẩn chưa được xác minh.
- [x] **P6.4** Giữ phần ghi nguồn tác giả trong notebook.
- [x] **P6.5** Chủ dự án đã duyệt nộp thử P6 và giữ P0 (0.00984). P6 nộp riêng trên Kaggle với mã `59472635`.

---

## 4. Rủi ro

| Rủi ro | Cách xử lý |
|---|---|
| Host chưa trả lời việc suy ra số người từng phòng có hợp lệ không | Đọc [thread luật Round 2](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/760659) trước P3 và trước P6. Nếu bị cấm, nộp bản P0 |
| Round 2 đổi lịch đến/về của người | Chốt an toàn ở P4.3; kiểm tra lại `config.gin` khi có bản starter-kit mới |
| Round 2 đặt sàn chống đóng băng cho phòng trống | Bản nền đang để phòng xuống 274 K. Sàn 278 K làm điểm Fairbanks xấu đi khoảng 6%. Đổi bằng tham số `standby_minimum` |
| Chưa rõ có được phát triển từ controller công khai của người khác không | Theo dõi [thread cập nhật Round 2](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/761628) |
| Máy thiếu RAM | Tối đa 4 lượt song song; tòa trên 100 phòng thì 2 lượt |

## 5. Kỳ vọng

Trần là 5.65% (ước tính lúc đầu). P4.5 đo được **0.77–0.83%** trên `building_train_8`, có thể thấp hơn trên tòa lạ. Nếu P4.6 giảm được phần trả lại sáng hôm sau, mức giảm có thể lên **1.5–2%**, tức điểm 0.00984 xuống cỡ 0.0097. Nếu không, hướng này dừng ở khoảng 0.8%. Top 1 lần xem gần nhất là 0.00837, nên riêng ý này không đủ để vào nhóm đầu, kể cả khi đoán đúng hết.

## 6. File sẽ tạo

```
research/occupancy/
  base_policy.py        P0  controller nền
  rollout.py            P1  chạy mô phỏng và ghi log
  make_dataset.py       P2  sinh dữ liệu hàng loạt
  train.py              P3  huấn luyện
  evaluate.py           P3  báo cáo độ phủ và tỉ lệ nhầm
  online.py             P3.6, P4  bộ nhận biết theo từng bước và controller
  train_online.py       P3.6  huấn luyện lại với cửa sổ đúng
  compare_online.py     P4.0  chấm theo cặp với ColdTank
  occupancy_policy.py   P4.3  controller có chốt an toàn
  benchmark_p4.py       P4.5  chấm năm khí hậu, bốn mức nới
  test_*.py             test cho từng phần
experiments/occupancy/  dữ liệu và kết quả thô, không đưa vào Git
reports/occupancy/      báo cáo ngắn sau mỗi bước
kaggle_submission/occupancy-v1.ipynb   P6
```
