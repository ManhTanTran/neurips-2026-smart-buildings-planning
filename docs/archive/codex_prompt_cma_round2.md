# Prompt cho Codex: kiểm tra v5 và CMA-ES lượt 2 trên nền v4

> Dán toàn bộ phần dưới đường kẻ vào Codex. Làm việc trong `.` (Windows, PowerShell). Trả lời và viết báo cáo bằng tiếng Việt.

---

## Vai trò

Bạn là kỹ sư tối ưu điều khiển HVAC, có kinh nghiệm tinh chỉnh tham số bằng CMA-ES và đánh giá chống overfit.

## Bối cảnh

- **Cuộc thi:** Kaggle NeurIPS 2026 Smart Buildings, điểm thấp hơn là tốt hơn. Nhóm top (hạng 2–12) đạt khoảng 0.0086.
- **Lịch sử nằm trong `hvac/versions.json` và `docs/VERSIONS.md`:**

| Bản | Dev 14 cặp | Kaggle |
|---|---:|---:|
| v0 HBD | 0.00939262 | 0.00953 |
| v3 CMA lượt 1 (`g04-06`) | 0.00922580 | **0.00944** |
| v4 tắt AHU bước cuối | 0.00921402 (−0,128%) | chưa nộp |
| v5 xả bình nước nóng | 0.00921402 (+0,000014%) | loại |

- **Bài học từ Kaggle:**
  - Các lớp nhỏ (E4, P6, v4) chỉ đổi 0–0,1%.
  - Tinh chỉnh tham số là thay đổi duy nhất tạo khác biệt rõ. Trên Kaggle, mức giảm chỉ còn khoảng **một nửa** mức đo trên dev.
  - Bảng công khai làm tròn tới 0.00001 (khoảng 0,1%).
- **CMA-ES lượt 1** (`research/energy/tune_hbd.py`, kết quả ở `experiments/energy/cma/c5c7e7bd90e5/`):
  - 15 tham số, 4 thế hệ × 10 ứng viên;
  - 5 tòa huấn luyện (`TRAIN`), mỗi lượt 4 ngày, seed 73001, `sigma0 = 0.16`.
  - Có 5 tham số chạm hoặc sát biên:

| Tham số | `g04-06` | Biên cũ |
|---|---:|---|
| `GAIN_RATE` | 0.0150 | (0.015, 0.10), chạm biên dưới |
| `OCC_RELEASE_WARM` | 11.999 | (3, 12), chạm biên trên |
| `LEAD_MAX_HOURS` | 2.995 | (1.5, 3.0), chạm biên trên |
| `DISTURBANCE_RATE` | 0.7805 | (0.2, 0.8), sát biên trên |
| `HOT_WATER_BOOST` | 349.97 | (343, 350), sát biên trên. 350 K là trần của simulator, **không nới** |

- **Môi trường:** `..\.venv-r2\Scripts\python.exe -X utf8 -m ...`, chạy từ thư mục gốc repo. Máy 16 GB RAM: tối đa 3 tiến trình mô phỏng song song, kiểm tra RAM trống trước khi chạy.

## Việc 1: kiểm tra v5 có thực sự kích hoạt không (làm trước, nhanh)

Điểm v5 trùng v4 tới 8 chữ số. Nhiều khả năng lớp xả bình gần như không bao giờ chạy.

1. Thêm bộ đếm chẩn đoán vào `V5Policy`, không đổi hành vi. Ghi lại:
   - số bước điều kiện xả đúng;
   - số bước lệnh nhiệt độ nước thực sự khác v4;
   - nhiệt độ nước đo được và lệnh nước trong giờ cuối ca.
2. Chạy v4 và v5 trên 2 kịch bản sàng lọc (`building_train_8/fairbanks_8` và `atlanta_1`, 1.440 bước, seed 72001).
3. Kết luận theo một trong ba trường hợp:
   - **Không kích hoạt:** tìm nguyên nhân (cách tính `remaining`, điều kiện van `< 0.95`, lệnh nước bị ghi đè ở chỗ khác…) và ghi trong `versions.json` là "không kích hoạt", không ghi "không có lợi".
   - **Có kích hoạt nhưng lệnh không đổi:** ví dụ v3 đã giữ nước sát 310 K vào cuối ngày. Ghi rõ điều đó.
   - **Có kích hoạt và lệnh khác:** ghi nhận điểm không đổi là kết quả thật.
4. **Không sửa logic v5 rồi chấm lại 14 cặp** trong prompt này. Chỉ báo cáo, kèm đề xuất sửa nếu có lỗi.

## Việc 2: CMA-ES lượt 2 trên nền v4

### Chuẩn bị

- Cho `tune_hbd.py` nhận bản nền `hvac:v4` qua `policy_type`, bộ biên mới, điểm xuất phát và thư mục kết quả riêng. Giữ nguyên cách chạy song song, ghi kết quả và khôi phục khi bị ngắt.
- **Không ghi đè** `experiments/energy/cma/c5c7e7bd90e5/` hay `selected.json`/`confirmed.json` của lượt 1. Lượt 2 ghi vào thư mục mới có hash manifest riêng.
- **Thêm một tham số mới:** `MORNING_SLACK_STEPS`. Đây là số bước HBD cho phòng vào dải trước giờ làm, hiện được viết cứng là `3` trong `steps_left = wait * 12 - 3` ở `_targets`.
  - Đưa nó thành hằng số trong `constants.py` của v1 (giá trị 3.0) để mọi bản kế thừa dùng chung.
  - Kiểm tra lệnh v1–v4 vẫn khớp từng byte sau thay đổi.
  - Biên tìm kiếm: (0.5, 4.0).
  - Repo tham khảo `manhtranVN/ML` thấy giảm khoảng thời gian đến sớm từ 10 xuống 5 phút có lợi, còn bằng 0 thì vào trễ.
- **Bộ biên mới** (các tham số còn lại giữ biên cũ):

| Tham số | Biên mới |
|---|---|
| `GAIN_RATE` | (0.005, 0.10) |
| `OCC_RELEASE_WARM` | (3, 18) |
| `LEAD_MAX_HOURS` | (1.5, 4.5) |
| `DISTURBANCE_RATE` | (0.2, 0.98). Nếu tham số này là hệ số trộn (EMA) thì phải nhỏ hơn 1, hãy kiểm tra trong code trước |
| `MORNING_SLACK_STEPS` | (0.5, 4.0), mới |

- **Điểm xuất phát:** `g04-06` (và `MORNING_SLACK_STEPS = 3`), quy đổi sang thang [0, 1] theo biên mới. `sigma0 = 0.10`, nhỏ hơn lượt 1, vì đã ở gần vùng tốt.
- **Tập huấn luyện mở rộng chống overfit:** giữ 5 tòa cũ, thêm **3 tòa** từ `experiments/occupancy/p2/scenarios/`:
  - ưu tiên một tòa Minneapolis và hai khí hậu đang có điểm cao nhất;
  - **không trùng tòa** với 14 cặp dev (hàm `train_cases` đã chặn điều này) và không trùng tòa D5 (`d5-final.yaml`);
  - mỗi lượt vẫn 4 ngày, seed người 73001. Không dùng seed 17321.
- **Quy mô:** 6 thế hệ × 12 ứng viên × 8 tòa, khoảng 576 lượt.
  - Ước tính thời gian theo tốc độ lượt 1 trước khi chạy và ghi vào báo cáo.
  - Nếu ước tính vượt 12 giờ, giảm xuống 5 thế hệ × 10 ứng viên và ghi lý do.
  - Chạy nền, có khôi phục khi bị ngắt.

### Chọn và xác nhận

- **Chọn đúng 1 ứng viên** theo điểm trung bình trên tập huấn luyện. Bản nền so sánh là v4 chạy trên cùng 8 tòa. Khóa bộ tham số bằng SHA-256 **trước khi** chạy dev.
- **Chấm 14 cặp dev một lần duy nhất**, theo cặp với v4 (dùng kết quả dev đã lưu của v4, không chạy lại).
- **Điều kiện qua:**
  - trung bình 14 cặp tốt hơn v4;
  - không khí hậu nào xấu đi quá 1%;
  - phạt tiện nghi không tăng quá 25% phần tiết kiệm;
  - khoảng bootstrap 95% nằm hoàn toàn dưới 0.
- **Không** chọn lại ứng viên khác sau khi đã xem điểm dev. Nếu ứng viên trượt, ghi "loại" và dừng.
- Báo thêm những tham số vẫn chạm biên mới, nếu có.

### Đóng gói

- Nếu qua, tạo `hvac/policies/v6_cma2/`: lớp con của v4, chỉ gán 16 tham số đã khóa.
- Thêm mục v6 vào `versions.json` (cha là v4), sinh lại `docs/VERSIONS.md` và viết `reports/versions/v6.md`.
- Sinh `kaggle_submission/v6_cma2.ipynb` bằng `tools/build_notebook.py`. Kiểm tra:
  - lệnh khớp từng byte qua 2.016 bước;
  - ngoài thư viện chuẩn chỉ import `numpy` và `kaggle_evaluation`;
  - có ghi nguồn và giấy phép Apache-2.0 của HBD.
- **Khuyến nghị nộp** chỉ khi v6 giảm **ít nhất 0,5%** trên dev so với v4. Nếu thấp hơn, ghi "giữ cục bộ, chưa đáng nộp".

## Ràng buộc

- **Không nộp Kaggle, không đọc hay in `kaggle_api.txt`.**
- **Git:**
  - commit lên `main` chỉ sau khi xong mỗi việc;
  - chọn tệp theo danh sách cho phép như `docs/codex_prompt_merge_main.md`;
  - quét bí mật trước khi commit;
  - không `--force`;
  - không commit `experiments/**` (trừ manifest nhỏ được `.gitignore` cho phép), `Tham_khao/`, `.agents/`.
- **Không sửa `starter-kit/`.** Không ghi đè kết quả lượt 1.
- **Policy chỉ dùng quan sát và metadata của lượt hiện tại.**
  - Không giữ trạng thái giữa các kịch bản.
  - Không so thời tiết với dữ liệu ngoài.
  - Không tái tạo lịch người.
  - Không hạ phòng xuống dưới 0 °C.
- **Báo cáo trung thực:** nêu cỡ mẫu, khoảng bootstrap, và nói rõ khi mức chênh nằm trong sai số.

## Kết quả cần trả về

1. Việc 1: v5 kích hoạt bao nhiêu bước, lệnh nước có khác v4 không, nguyên nhân và đề xuất.
2. Việc 2:
   - ước tính và thời gian chạy thực tế;
   - đường cong điểm huấn luyện tốt nhất theo từng thế hệ;
   - bộ tham số đã khóa so với `g04-06`;
   - tham số còn chạm biên.
3. Kết quả dev của v6 so với v4: trung bình, bootstrap, từng khí hậu, từng cặp, quyết định.
4. Notebook v6 (nếu qua) cùng SHA-256 và khuyến nghị có nên nộp hay không.

## Tự kiểm tra trước khi báo xong

- [ ] Lệnh v1–v4 vẫn khớp từng byte sau khi đưa `MORNING_SLACK_STEPS` thành hằng số.
- [ ] Tập huấn luyện không trùng tòa dev hay D5.
- [ ] Ứng viên được khóa trước khi chấm dev, và dev chỉ chấm một lần.
- [ ] Kết quả lượt 1 không bị ghi đè.
- [ ] `docs/VERSIONS.md` sinh lại không lỗi.
