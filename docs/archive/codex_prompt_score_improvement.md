Bạn làm việc trong repo `.` (Windows, PowerShell). Đây là bài Kaggle **NeurIPS 2026 Smart Buildings**: điều khiển HVAC cho tòa nhà mô phỏng. Điểm = trung bình mỗi bước của 0.6·tiện nghi + 0.2·chi phí năng lượng + 0.2·carbon, **thấp hơn là tốt hơn**.

- **Bản nền:** `ColdTankPolicy` trong `research/occupancy/base_policy.py`, Kaggle **0.00984**.
- **Mục tiêu:** giảm điểm về phía nhóm dẫn đầu (khoảng 0.0086).

Trả lời và viết báo cáo bằng tiếng Việt.

## Đọc trước
1. `docs/score_improvement_plan.md`: kế hoạch E1–E6, phân tích điểm và các nguồn tham khảo. **Đây là tài liệu chính.**
2. `research/energy/breakdown.py`: chạy một controller và ghi điểm theo giờ, theo thiết bị, theo thành phần reward. Có thể chọn policy bằng `--policy module:Class`.
3. `research/energy/external/heat_balance_dispatch.py`: mã policy chép nguyên văn từ notebook Kaggle công khai `nmindui/smartbuildingbynmindui` (Apache-2.0, điểm Kaggle 0.00953). Chỉ dùng `math`, `re`, `numpy`. **Chưa từng chạy.** Chủ dự án đồng ý cho chạy cục bộ.
4. `docs/occupancy_inference_plan.md` và `reports/occupancy/p5_2.md`, `p6.md`: hướng nhận biết phòng trống đã xong. Bản P6 (`kaggle_submission/occupancy-v1.ipynb`) giảm 0.21% trên D5.

## Môi trường
- Simulator: `..\.venv-r2\Scripts\python.exe` (Python 3.12, numpy, scikit-learn). Chạy module từ thư mục gốc repo với `-X utf8`, ví dụ:

  ```powershell
  ..\.venv-r2\Scripts\python.exe -X utf8 -m research.energy.breakdown building_train_8/atlanta_1 --policy research.energy.external.heat_balance_dispatch:HeatBalanceDispatchPolicy
  ```
- **Kịch bản:** `starter-kit/smart_buildings/training_scenarios/building_train_N/<khí_hậu>_M/config.gin`. Kịch bản tự sinh nằm ở `experiments/occupancy/p2/scenarios/`.
- **Tốc độ:** khoảng 1–7 phút cho 1440 bước với tòa 30 phòng.
- **RAM:** máy 16 GB. Mỗi lượt cần 0.7–1.4 GB. Chạy tối đa 2–3 lượt song song và kiểm tra RAM trống trước.
- **Tiến trình đang chạy:** `research/controllers/continue_iteration2_rule_studies.py` và `run_structural_phases.py` thuộc việc khác. **Không dừng hay sửa chúng.**

## Việc cần làm, theo thứ tự

**E1: chấm Heat-Balance Dispatch (HBD) theo cặp với ColdTank**
- Chạy HBD trên 5 kịch bản `building_train_8/{atlanta_1, denver_6, fairbanks_8, phoenix_4, singapore_7}`, 1440 bước, seed 72001.
- Dữ liệu ColdTank cùng cấu hình đã có trong `experiments/energy/breakdown/building_train_8__<case>.npz`. File của HBD sẽ có hậu tố `-HeatBalanceDispatchPolicy`.
- Báo theo từng khí hậu:
  - đổi điểm (%);
  - phần tiện nghi, năng lượng, carbon;
  - điểm theo giờ, đặc biệt khung 5–7h.
- Nếu HBD tốt hơn trung bình ít nhất 1% và không khí hậu nào xấu đi quá 1%, xác nhận trên 14 cặp phát triển 30 ngày của P5.1 (seed 71004, danh sách cặp trong `research/occupancy/` và `reports/occupancy/p5_1.md`). Nếu qua, HBD thành bản nền mới.

**E2: khởi động buổi sáng dựa trên mô hình**
- Khung 5–7h chiếm 20–47% điểm.
- Thử trên bản nền tốt nhất:
  - mô phỏng mô hình nhiệt từng phòng tới giờ làm việc;
  - chỉ sưởi hoặc làm mát hết công suất khi chậm thêm 2 bước sẽ không kịp vào dải tiện nghi;
  - bắt đầu muộn nhất có thể, không vượt quá 3 giờ trước giờ làm.
- So với lịch khởi động hiện tại của bản nền.

**E3: làm mát ban đêm bằng gió ngoài**
- Trong khoảng 3 giờ trước ngày cần làm lạnh, nếu gió ngoài mát hơn gió hồi ít nhất 3 K, chạy AHU với hồi gió 0, áp suất thấp, không sưởi.

**E4: biên tiện nghi theo nhiễu từng phòng**
- Biên = 0.06 + 2.5·độ lệch dự báo gần đây, giới hạn trong 0.06–0.5 K.
- Thử hẹp biên phía làm mát sau 9 giờ.

**E5: ghép nhận biết phòng trống của P6 vào bản nền tốt nhất**
- Code: `research/occupancy/online.py`, `occupancy_policy.py`, mô hình `experiments/occupancy/p3/online/models.joblib`.
- Chú ý: HBD đã có lớp nhả phòng riêng. So từng lớp riêng rồi so khi ghép.

**E6: sàn nhiệt 268 K khi tòa trống**
- **Chỉ làm nếu** ban tổ chức cho phép phòng xuống dưới 0 °C khi trống. Xem thread https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/765646. Nếu chưa có câu trả lời, ghi lại và bỏ qua.

**Mỗi hướng:**
- Sàng lọc trên 5 kịch bản `building_train_8`, rồi xác nhận trên 14 cặp phát triển.
- **Điều kiện qua:** trung bình tốt hơn bản nền hiện tại, không khí hậu nào xấu đi quá 1%, phạt tiện nghi không tăng quá 25% phần tiết kiệm.
- Viết báo cáo ngắn vào `reports/energy/<hướng>.md` và cập nhật bảng trạng thái trong `docs/score_improvement_plan.md`.

## Quy tắc bắt buộc
- **Không sửa `starter-kit/`.** File sinh ra ghi vào `experiments/energy/` (Git bỏ qua).
- **Không dùng seed người 17321** (seed công khai). Không đọc trạng thái ẩn của simulator trong policy.
- **Không làm các việc có thể bị loại:** giữ trạng thái giữa các kịch bản, so thời tiết với bộ dữ liệu bên ngoài, tái tạo lịch người.
- **D5** (`d5-final.yaml`) chỉ được chấm **một lần** cho ứng viên cuối cùng, sau khi đã khóa mã bằng SHA-256. Không chỉnh tiếp rồi chấm lại.
- **So sánh luôn theo cặp:** cùng kịch bản, cùng seed người, cùng số bước.
- **Không đọc hay in nội dung `kaggle_api.txt`.** Không nộp lên Kaggle, không commit, không push nếu chủ dự án chưa đồng ý rõ ràng.
- **Mã lấy từ notebook công khai** phải giữ ghi nguồn tác giả và giấy phép khi đóng gói.
- **Báo cáo trung thực:** nêu cỡ mẫu, ghi rõ khi kết quả nằm trong sai số, không chọn lọc kịch bản.

## Kết quả cần trả về
1. Bảng E1: ColdTank và HBD theo từng khí hậu, cả theo khung giờ.
2. Kết quả từng hướng E2–E6 đã thử, kèm quyết định qua hay không.
3. Ứng viên tốt nhất và mức giảm so với ColdTank trên 14 cặp phát triển.
4. Đề xuất có nên đóng gói notebook mới hay không. Chỉ đóng gói vào `kaggle_submission/`, không nộp.

## Cập nhật 07/12/2026 (tối): đọc trước khi làm tiếp

**1. Bản nền là HBD, không phải ColdTank.**
- Trên 14 cặp phát triển, HBD tệ hơn ColdTank 0.275% (`reports/energy/e1-dev.md`), nhưng khoảng bootstrap là −0.58% đến +1.46%, tức nằm trong sai số.
- Gần như toàn bộ phần thua đến từ một cặp: `building_0610/phoenix_7` (+5.99%, phạt tiện nghi 0.000054 lên 0.00109). Bỏ cặp này đi thì HBD tốt hơn.
- Trên Kaggle, HBD đạt **0.00953**, ColdTank 0.00984 (−3.2%). Kaggle chấm trên tòa ẩn thật nên được ưu tiên hơn tập phát triển tự sinh.
- Vì vậy dừng nhánh E2 trên ColdTank. Mọi hướng tiếp theo đều làm trên HBD.

**2. Kết quả thử nhanh trên HBD đã có, không cần chạy lại.**
- Cấu hình: `building_train_8`, fairbanks_8 và phoenix_4, 1.440 bước, seed 72001. Nhật ký ở `experiments/energy/kaggle_phases.json`.

| Lớp trên HBD | Fairbanks | Phoenix | Kết luận |
|---|---:|---:|---|
| E2 `HbdLatestStart` | +9.53% | +3.24% | Bỏ. Tiện nghi tăng mạnh |
| E2b `HbdColdRamp` (`research/energy/kaggle_layers.py`) | +10.70% | 0.00% | Bỏ |
| E3 `HbdNightFlush` | 0.00% | 0.00% | Không kích hoạt lần nào |
| E4 `HbdAdaptiveMargin` | +0.15% | −0.28% | Gần hòa |
| E5 `HbdP6` | −0.46% | −1.20% | Tốt |

- Đã đóng gói và nộp 3 notebook: `energy-hbd`, `energy-hbd-e4`, `energy-hbd-p6`. Script tạo là `research/energy/build_phase_notebooks.py`. Đang chờ điểm Kaggle, chủ dự án sẽ báo lại.

**3. Việc tiếp theo, theo thứ tự.**
- **(a) Sửa lỗi tiện nghi của HBD ở `building_0610/phoenix_7`.**
  - Ghi theo giờ bằng `breakdown.py --policy` để tìm giờ nào và phòng nào lệch khỏi dải, rồi xác định nguyên nhân (thiếu công suất làm mát, nhả phòng sai, khởi động trễ…).
  - Sửa sao cho không làm xấu các cặp khác. Cặp này một mình đáng khoảng 0.4% trên 14 cặp.
- **(b) Tinh chỉnh đồng thời tham số HBD bằng CMA-ES**, trên nền HBD + P6 nếu điểm Kaggle của `energy-hbd-p6` tốt hơn 0.00953, nếu không thì trên HBD.
  - Tham số cần chỉnh: `BASE_MARGIN`, `MARGIN_SIGMA`, `COMFORT_W_PER_K`, `ELECTRIC_WEIGHT`, `LEAD_BASE_HOURS`, `LEAD_HOURS_PER_K`, `LEAD_MAX_HOURS`, `HOT_WATER_ACTIVE`, `HOT_WATER_IDLE`, `HOT_WATER_BOOST`, `EMPTY_CONFIRM_HOURS`, `OCC_RELEASE_COLD`, `OCC_RELEASE_WARM`, `DISTURBANCE_RATE`, `GAIN_RATE`.
  - Hàm mục tiêu: điểm trung bình trên tập huấn luyện, chọn tòa và khí hậu đa dạng, 3–5 ngày mỗi lượt, cùng seed người cố định. Không dùng seed 17321. Không dùng các tòa trong 14 cặp phát triển.
  - Giữ 14 cặp phát triển làm tập kiểm tra cuối.
  - Tham khảo: bài công khai cpu_b + occupancy nhờ tinh chỉnh kiểu này mà được thêm 2.47%.
- **(c) Đóng gói bộ tham số tốt nhất** bằng `build_phase_notebooks.py` (thêm lớp con chỉ gán hằng số), kiểm tra lệnh khớp từng byte, ghi vào `kaggle_submission/`. Không nộp.
