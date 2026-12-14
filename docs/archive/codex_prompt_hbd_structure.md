# Prompt cho Codex: dựng cấu trúc dự án theo phiên bản, phát triển từ HBD

> Dán toàn bộ phần dưới đường kẻ vào Codex. Làm việc trong `.` (Windows, PowerShell). Trả lời và viết báo cáo bằng tiếng Việt.

---

## Vai trò

Bạn là kỹ sư Python cấp cao, chuyên điều khiển HVAC dựa trên mô hình vật lý và kiểm thử tái lập. Bạn quen làm việc với nhiều phiên bản controller phải nhúng gọn vào một notebook Kaggle.

## Bối cảnh

- **Cuộc thi:** Kaggle NeurIPS 2026 Smart Buildings. Điểm = trung bình mỗi bước của 0.6·tiện nghi + 0.2·năng lượng + 0.2·carbon. **Thấp hơn là tốt hơn.**
- **Bản nền:** Heat-Balance Dispatch (HBD) của nmindui, Apache-2.0, Kaggle **0.00953**. Bản sao nằm ở `research/energy/external/heat_balance_dispatch.py`. Bản đóng gói `kaggle_submission/energy-hbd.ipynb` của mình cũng ra đúng 0.00953.
- **Đã thử trên Kaggle, không giúp:** ghép P6 (0.00954) và E4 (0.00955).
- **Đã qua tập phát triển:** chốt áp suất làm mát Phoenix, bản cuối là nhánh `hbd-hotguard` (lớp `HbdHotWeatherCoolingPressure` trong `research/energy/policies.py`). Giảm 0.185% trên 14 cặp, bootstrap −0.482% đến −0.018%. Xem `reports/energy/phoenix_comfort.md` và `reports/energy/phoenix-guard-dev.md`.
- **CMA-ES đã xong:** bộ `g04-06` trên `hbd-hotguard` đạt 0.00922580 trên 14 cặp, giảm 1.594%. Xem `reports/energy/cma_hbd.md`, `experiments/energy/cma/selected.json`, `confirmed.json`. Notebook `kaggle_submission/energy-hbd-cma.ipynb` (SHA-256 `46c55036…`) đang chờ điểm Kaggle.
- **Đang có sẵn:**
  - Chạy và chấm: `research/energy/breakdown.py`, `research/energy/study.py`. Hàm `policy_type(arm)` ánh xạ tên nhánh sang class.
  - Đóng gói: `research/energy/package.py` (`make_notebook`, `verify` so lệnh từng byte) và `research/energy/build_phase_notebooks.py`.
  - Tinh chỉnh: `research/energy/tune_hbd.py` (CMA-ES, `tuned_policy(base, params)`).
- **Mẫu tổ chức muốn theo:** repo công khai https://github.com/manhtranVN/ML.
  - Mỗi phiên bản controller là một thư mục riêng trong `smart_buildings/policies/` (`v7_clean/`, `v8_paper_mpc/`, …), tách thành `constants.py`, `schedule.py`, `thermal_id.py`, `ahu_mpc.py`, `hws_opt.py`, `policy.py`.
  - Có script sinh notebook cho từng bản, bảng lịch sử điểm Kaggle trong README, và `docs/ARCHITECTURE.md` mô tả module cùng bài học ablation.
  - **Chỉ lấy cách tổ chức. Không chép code của repo đó.**
- **Môi trường:** `..\.venv-r2\Scripts\python.exe -X utf8 -m ...`, chạy từ thư mục gốc repo. Máy 16 GB RAM: tối đa 2–3 lượt mô phỏng song song.

## Mục tiêu

Dựng một gói mới `hvac/`, trong đó mỗi phiên bản controller phát triển từ HBD là một thư mục riêng. Mỗi phiên bản phải có đủ bốn thứ: lệnh khớp kiểm chứng được, lệnh chấm thống nhất, notebook Kaggle sinh tự động và một dòng trong bảng lịch sử. Sau đó dùng cấu trúc này để thêm các phiên bản v2–v5.

## Cấu trúc đích

Thư mục phiên bản đặt tên `v<số>_<nội dung phát triển>`, không có tiền tố `hbd`. Ví dụ `v4_last_step`. Mã ngắn để gọi là `v3`.

```
hvac/
  __init__.py
  registry.py                  # "v0" -> class (tra theo số, tên thư mục có thêm phần mô tả); danh sách phiên bản và cha của từng bản
  common/                      # hàm dùng chung thuần numpy (giải mã giờ/thứ, đổi đơn vị, mã hóa action)
  policies/
    v0_baseline/               # HBD nguyên bản, chép nguyên văn, KHÔNG sửa
      policy.py
      SOURCE.md                # nguồn, phiên bản 2, Apache-2.0, điểm 0.00953
    v1_modular/                # tách HBD thành module, hành vi giữ nguyên từng byte
      constants.py             # mọi hằng số và tham số tinh chỉnh được, một chỗ duy nhất
      observer.py              # mô hình nhiệt từng phòng, bù trễ một bước
      schedule.py              # giờ/thứ, mục tiêu dải nhiệt, khởi động buổi sáng, ngày trống
      dispatch.py              # chọn điểm vận hành AHU, van gió, coil
      hot_water.py             # nhiệt độ nước nóng, áp suất bơm
      occupancy.py             # OccupancySense
      policy.py                # lắp các module; get_action
    v2_hot_guard/              # v1 + chốt áp suất làm mát khi trời nóng (bản sửa Phoenix)
    v3_cma/                    # v2 + bộ tham số CMA-ES g04-06
    v4_last_step/              # v3 + tắt AHU ở bước cuối ca
    v5_tank_drain/             # v4 + xả bình nước nóng cuối ngày
tools/
  run_version.py               # chấm một phiên bản: --suite screen|dev, dùng lại research/energy/study.py
  build_notebook.py            # phiên bản -> kaggle_submission/<version>.ipynb, gộp thành một file, so lệnh từng byte
tests/hvac/
  test_parity.py               # v1 khớp v0 từng byte; mỗi notebook khớp policy gốc
docs/ARCHITECTURE.md           # sơ đồ module, luồng dữ liệu mỗi bước, bài học ablation
hvac/versions.json             # nguồn dữ liệu duy nhất cho lịch sử kết quả (xem mục "Ghi kết quả")
tools/update_versions.py       # sinh docs/VERSIONS.md từ versions.json
docs/VERSIONS.md               # bảng lịch sử điểm, sinh tự động, không sửa tay
reports/versions/<version>.md  # báo cáo ngắn từng phiên bản, theo mẫu cố định
```

Phiên bản sau **kế thừa** phiên bản trước (lớp con, hoặc ghi đè hằng số và hàm). Không chép lại toàn bộ code. `build_notebook.py` tự gộp chuỗi kế thừa thành các ô code theo đúng thứ tự.

## Các bước (làm đúng thứ tự, mỗi bước xong mới sang bước sau)

1. **Đọc trước:**
   - `docs/score_improvement_plan.md`, `research/energy/package.py`, `research/energy/study.py`, `research/energy/policies.py` (các lớp `HbdCoolingPressure` đến `HbdHotWeatherCoolingPressure` và cách `build_policy` ghép nhánh), `research/energy/tune_hbd.py`, `reports/energy/cma_hbd.md`;
   - README và `docs/ARCHITECTURE.md` của repo mẫu, để hiểu cách họ trình bày.
2. **v0_baseline:** chép nguyên văn `research/energy/external/heat_balance_dispatch.py`, kèm `SOURCE.md` và giấy phép.
3. **v1_modular:** tách module. Mọi hằng số đưa vào `constants.py` và giữ nguyên giá trị.
   - **Điều kiện qua:** lệnh của v1 khớp v0 từng byte qua 2.016 bước trên 2 tòa khác nhau, gồm cả tòa lớn nhất trong P2. Dùng logic so sánh của `package.verify`.
4. **Công cụ:**
   - Mở rộng `policy_type` trong `research/energy/study.py` để nhận tên dạng `hvac:vN`. Không viết lại bộ chạy.
   - Viết `tools/run_version.py` và `tools/build_notebook.py`.
   - **Điều kiện qua:** notebook sinh từ `v0` có lệnh khớp `kaggle_submission/energy-hbd.ipynb` từng byte. Ngoài thư viện chuẩn, notebook chỉ import `numpy` và `kaggle_evaluation`.
5. **v2_hot_guard:** chuyển `HbdCoolingPressure` và chuỗi lớp con tới `HbdHotWeatherCoolingPressure` sang cấu trúc mới, gộp thành một module.
   - **Điều kiện qua:** lệnh khớp nhánh `hbd-hotguard` cũ từng byte. Không chấm lại 14 cặp, chép số liệu từ báo cáo cũ.
6. **v3_cma:** lớp con của v2 chỉ gán 15 tham số của `g04-06` từ `experiments/energy/cma/selected.json` vào `constants.py` của v3.
   - **Điều kiện qua:** lệnh khớp từng byte với `tune_hbd.tuned_policy("hbd-hotguard", params)` và với `kaggle_submission/energy-hbd-cma.ipynb`. Không chấm lại 14 cặp.
7. **v4_last_step:** ở bước cuối của ca tiện nghi (bước mà bước kế tiếp có `comfort_mode_now` tắt, thường là 18:55), trả về lệnh tắt AHU, đóng van sưởi và hạ nước nóng về mức chờ.
   - Lý do: lệnh ở bước t chỉ ảnh hưởng nhiệt độ ở t+1, mà t+1 nằm ngoài giờ tiện nghi.
   - Xác định bước cuối từ quan sát và metadata (`evening_start_hour`, cờ comfort), không đoán theo đồng hồ hệ thống.
8. **v5_tank_drain:** trong khoảng `DRAIN_HOURS` (mặc định 1.0) trước khi hết ca, nếu không có van nào gần bão hòa thì đặt nhiệt độ nước nóng về mức chờ 310 K, để dùng hết nhiệt còn trong bình thay vì đốt thêm gas.
   - Thêm `DRAIN_HOURS` vào `constants.py`.
9. Chấm v4 và v5 theo quy trình dưới đây. Ghi kết quả theo mục "Ghi kết quả mỗi phiên bản", cập nhật `docs/ARCHITECTURE.md`.

## Quy trình chấm mỗi phiên bản mới (v4 trở đi)

- **Sàng lọc:** 5 kịch bản `building_train_8/{atlanta_1, denver_6, fairbanks_8, phoenix_4, singapore_7}`, 1.440 bước, seed 72001, so theo cặp với phiên bản cha.
- **Xác nhận:** 14 cặp phát triển 30 ngày (tập `dev` trong `study.py`), so theo cặp với phiên bản cha.
- **Điều kiện qua:**
  - trung bình 14 cặp tốt hơn phiên bản cha;
  - không khí hậu nào xấu đi quá 1%;
  - phạt tiện nghi không tăng quá 25% phần tiết kiệm.
- Báo cáo kèm khoảng bootstrap và nói rõ khi mức chênh nằm trong sai số.
- **Lưu ý về độ tin cậy:** thử nhanh trên 2 kịch bản từng cho −0.5% đến −1.2% nhưng Kaggle lại hòa. Không kết luận chỉ từ bước sàng lọc.

## Ghi kết quả mỗi phiên bản

Mỗi lần thêm hoặc chấm một phiên bản đều phải ghi kết quả, giống bảng lịch sử điểm trong README của repo mẫu. Phiên bản bị loại cũng phải ghi.

**1. `hvac/versions.json` là nguồn duy nhất.** Mỗi phiên bản một mục:

```json
{
  "id": "v3",
  "folder": "v3_cma",
  "parent": "v2",
  "change": "Bộ tham số CMA-ES g04-06 (15 tham số)",
  "parity": {"against": "tune_hbd.tuned_policy(hbd-hotguard)", "steps": 2016, "rooms": 43, "ok": true},
  "screen": {"cases": 5, "steps": 1440, "seed": 72001, "mean": null, "delta_vs_parent_pct": null},
  "dev": {"pairs": 14, "steps": 8640, "seed": 71004, "mean": 0.00922580, "delta_vs_parent_pct": -1.594,
          "bootstrap_pct": null, "per_climate_pct": {"Atlanta": -0.841, "Denver": -4.873}},
  "kaggle": {"public": null, "submitted": null, "notebook": "kaggle_submission/energy-hbd-cma.ipynb", "sha256": "46c55036…"},
  "decision": "giữ",
  "report": "reports/energy/cma_hbd.md"
}
```

- Trường nào chưa có số thì để `null`. Không tự điền điểm Kaggle: chủ dự án sẽ báo.
- `decision` chỉ nhận `giữ`, `loại` hoặc `chờ Kaggle`.

**2. Điền sẵn lịch sử đã có** (chép số từ báo cáo cũ, không chạy lại):

| id | Thay đổi | Dev 14 cặp | Kaggle | Quyết định | Nguồn |
|---|---|---|---|---|---|
| v0 | HBD nguyên bản | 0.00939262 (+0.275% so với ColdTank) | 0.00953 | giữ | `reports/energy/e1-dev.md` |
| v1 | Tách module | Giống v0 (khớp từng byte) | Giống v0 | giữ | |
| v2 | Chốt áp suất khi trời nóng | 0.00937526 (−0.185%) | Chưa nộp | giữ | `reports/energy/phoenix-guard-dev.md` |
| v3 | CMA-ES g04-06 | 0.00922580 (−1.594%) | Chờ | chờ Kaggle | `reports/energy/cma_hbd.md` |

Thêm một mục **"Đã thử và loại"** trong `versions.json`, không cần thư mục code, cho các nhánh trên HBD:
- E2 khởi động muộn: screen +9.545%, `reports/energy/e2.md`.
- Làm ấm từ từ đêm lạnh: Fairbanks +10.70%.
- E3 làm mát đêm: không kích hoạt.
- E4: Kaggle 0.00955.
- P6: Kaggle 0.00954.

Lấy số liệu từ `experiments/energy/kaggle_phases.json` và `docs/score_improvement_plan.md`.

**3. `tools/update_versions.py`** sinh `docs/VERSIONS.md` từ `versions.json`, gồm ba phần:
- bảng lịch sử, mỗi phiên bản một dòng: id, thay đổi, dev, Δ so với cha, Kaggle, quyết định, link báo cáo;
- bảng "Đã thử và loại";
- dòng **bản tốt nhất hiện tại**, chọn theo điểm Kaggle nếu có, nếu không thì theo dev.

Thêm vào `README.md` ở gốc repo một mục ngắn trỏ tới `docs/VERSIONS.md` và nêu bản tốt nhất.

**4. `reports/versions/<id>.md`** theo mẫu cố định:
- thay đổi gì, vì sao;
- kiểm tra khớp lệnh;
- bảng screen;
- bảng dev theo cặp và theo khí hậu, có bootstrap;
- điểm Kaggle (nếu có);
- quyết định.

Nếu đã có báo cáo cũ ở `reports/energy/`, chỉ cần tóm tắt và dẫn link, không chép lại.

**5. Khi chủ dự án báo điểm Kaggle,** chỉ sửa `versions.json` rồi chạy lại `tools/update_versions.py`.

## Ràng buộc

- **Không di chuyển, đổi tên hay xóa file nào trong `research/`, `kaggle_submission/`, `reports/`.** Các báo cáo cũ đang trỏ tới đường dẫn hiện tại. Gói `hvac/` được thêm song song.
- **Không dừng tiến trình đang chạy.** Trước khi chạy mô phỏng, kiểm tra RAM trống.
- **Mã trong `hvac/policies/` chỉ dùng `math`, `re`, `numpy`**, để nhúng được vào notebook.
- **Policy chỉ dùng quan sát và metadata của lượt hiện tại.** Không giữ trạng thái giữa các kịch bản, không so thời tiết với dữ liệu ngoài, không tái tạo lịch người, không dùng seed 17321.
- **Không hạ nhiệt độ phòng xuống dưới 0 °C** (luật chưa rõ, thread 765646).
- **Không sửa `starter-kit/`.** File sinh ra trong lúc chạy ghi vào `experiments/hvac/` (Git bỏ qua).
- **Giữ ghi nguồn và giấy phép Apache-2.0 của HBD** trong mã và trong mọi notebook.
- **Không đọc hay in `kaggle_api.txt`.** Không nộp Kaggle, không commit, không push khi chủ dự án chưa đồng ý rõ ràng.

## Kỹ năng nên dùng (nếu Codex có)

- **diagnosing-bugs:** khi lệnh không khớp từng byte ở bước 3–5, truy đến bước và phòng đầu tiên lệch, không sửa mò.
- **Kỹ năng về refactor hoặc kiến trúc:** khi tách module HBD ở bước 3.
- **Kỹ năng viết test:** cho `tests/hvac/test_parity.py`.

Nếu không có các kỹ năng này, làm thủ công theo đúng điều kiện qua của từng bước.

## Kết quả cần trả về

1. Cây thư mục `hvac/`, `tools/`, `tests/hvac/` đã tạo.
2. Kết quả kiểm tra khớp lệnh từng byte của v1, notebook v0, v2 và v3: số bước, tòa, SHA-256 notebook.
3. `docs/VERSIONS.md` sinh từ `hvac/versions.json`, có v0–v5, bảng "Đã thử và loại", kết quả screen và dev của v4, v5 và quyết định.
4. Danh sách notebook đã sinh trong `kaggle_submission/` và đề xuất bản nào nên nộp. Không nộp.

## Tự kiểm tra trước khi báo xong

- [ ] v1, v2 và v3 khớp lệnh từng byte. Có số bước và tòa đã kiểm.
- [ ] Mọi phiên bản, kể cả bị loại, đều có mục trong `versions.json`. `docs/VERSIONS.md` sinh lại không lỗi.
- [ ] Không file cũ nào trong `research/`, `kaggle_submission/`, `reports/` bị sửa, trừ phần mở rộng `policy_type` đã nêu.
- [ ] Notebook chỉ import thư viện cho phép và có ghi nguồn HBD.
- [ ] Mọi con số trong báo cáo có cỡ mẫu và nói rõ khi nằm trong sai số.
