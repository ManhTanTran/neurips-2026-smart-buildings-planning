# Prompt cho Codex: gộp v7 và phân rã điểm còn lại

> Dán toàn bộ phần dưới đường kẻ vào Codex. Làm việc trong `.` (Windows, PowerShell). Trả lời và viết báo cáo bằng tiếng Việt UTF-8.

---

## Vai trò

Bạn là kỹ sư điều khiển HVAC, làm việc theo kiểu đo trước rồi mới tối ưu.

## Bối cảnh

Đọc trước:
- `AGENTS.md`;
- `hvac/versions.json` và `docs/VERSIONS.md`;
- `docs/score_improvement_plan.md` (mục 7–8);
- `reports/energy/v6_preflush.md`, `reports/energy/sat_and_cold_stop.md`, `reports/energy/v7_occupancy_3k.md`;
- `hvac/policies/v4_last_step/`, `kaggle_submission/v6_rule.ipynb`.

| Bản | Nội dung | Dev 14 cặp | Kaggle |
|---|---|---:|---:|
| v3 | CMA-ES `g04-06` | 0.00922580 | 0.00944 |
| v4 | v3 + tắt AHU bước cuối ca | 0.00921402 | chưa nộp |
| v6_rule | v3 + làm mát sớm bằng gió ngoài theo quy tắc | chưa chấm dev | **0.00941** (tốt nhất) |

**Bài học đã rút ra:**
- Các thay đổi đánh đổi tiện nghi lấy năng lượng đều thất bại: CMA-ES lượt 2, nới dải 3 K, dừng làm mát sớm.
- Mô hình ML làm cổng quyết định không hơn quy tắc đơn giản: v6_ml hòa v6_rule.
- Nhóm top đạt khoảng 0.0086, cách chúng ta khoảng 9%.

**Điểm** = 0,6·tiện nghi + 0,2·năng lượng + 0,2·carbon, trung bình theo bước, càng thấp càng tốt.

**Môi trường:**
- Python: `..\.venv-r2\Scripts\python.exe -X utf8 -m ...`, chạy từ thư mục gốc repo.
- Máy 16 GB RAM: tối đa 3 tiến trình mô phỏng song song, kiểm tra RAM trống trước khi chạy.
- Lượt chạy nào dự kiến quá 2 phút thì chạy nền và có khôi phục khi bị ngắt.

## Việc 1: v7 = v4 + làm mát sớm của v6_rule

1. **Tách lớp làm mát sớm.**
   - Chuyển lớp làm mát sớm của `v6_rule.ipynb` thành mixin trong `hvac/policies/`, giữ nguyên mọi ngưỡng đã khóa trong `v6_preflush.md`.
   - Đăng ký `v6_preflush` (cha là v3) để có mã nguồn tương ứng với notebook đã chấm 0.00941.
   - Kiểm tra lệnh khớp từng byte với notebook `v6_rule.ipynb` qua ít nhất 864 bước trên `building_train_8/denver_6`, seed 72001.
2. **Tạo `hvac/policies/v7_last_step_preflush/`.**
   - Lớp con kết hợp lớp làm mát sớm với v4, không thêm logic mới.
   - Kiểm tra tương tác: khi tắt làm mát sớm, v7 phải khớp từng byte với v4. Khi tắt lớp bước cuối, v7 phải khớp từng byte với v6_preflush.
   - Đếm số bước mà hai lớp cùng muốn đổi lệnh. Kỳ vọng là 0, vì một lớp chạy trước giờ làm còn lớp kia chạy cuối ca. Nếu khác 0 thì báo cách xử lý.
3. **Chấm.**
   - **Screen:** 5 cặp, 1.440 bước, seed 72001, so với v4.
   - **Dev:** 14 cặp, 8.640 bước, seed 71004, **một lần duy nhất**. So theo cặp với kết quả dev đã lưu của v4, không chạy lại v4.
   - Báo các mục sau:
     - điểm trung bình;
     - khoảng bootstrap ghép cặp 95%;
     - điểm từng khí hậu;
     - ca xấu nhất;
     - tỷ lệ phạt tiện nghi trên phần tiết kiệm;
     - số bước kích hoạt của từng lớp.
   - Đồng thời chấm dev cho `v6_preflush` để có điểm dev cho bản đang dẫn Kaggle.
4. **Điều kiện đề xuất nộp:**
   - trung bình dev tốt hơn cả v4 lẫn v6_preflush;
   - không khí hậu nào xấu đi quá 1%;
   - phạt tiện nghi không tăng quá 25% phần tiết kiệm.

   Mức giảm nhỏ cũng chấp nhận, vì đây là gộp hai lớp đã có bằng chứng.
5. **Đóng gói.**
   - Sinh `kaggle_submission/v7_last_step_preflush.ipynb` bằng `tools/build_notebook.py`.
   - Lệnh phải khớp từng byte qua 2.016 bước.
   - Ngoài thư viện chuẩn chỉ import `numpy` và `kaggle_evaluation`.
   - Có ghi nguồn và giấy phép Apache-2.0 của HBD.
   - Cập nhật `versions.json`, sinh lại `docs/VERSIONS.md` và viết `reports/versions/v7.md`. **Không nộp Kaggle.**

## Việc 2: phân rã điểm còn lại

Mục tiêu là biết khoảng cách tới top nằm ở đâu, trước khi thử ý tưởng mới. **Không viết policy mới trong việc này.**

1. **Nguồn dữ liệu:**
   - Ưu tiên tái dùng log từng bước của lượt dev v7 ở việc 1. Nếu thiếu trường thì bổ sung logger vào lượt chạy đó, không chạy lại riêng.
   - Mỗi bước cần ghi:
     - ba thành phần điểm, đã nhân trọng số;
     - điện của quạt, máy lạnh và bơm, cùng gas của boiler;
     - số phòng ngoài dải và độ lệch K·bước, tách theo phía nóng và phía lạnh;
     - số người;
     - lệnh AHU.
2. **Bảng phân rã** theo 3 chiều:
   - **Thành phần:** tiện nghi, năng lượng, carbon.
   - **Khung giờ:**
     - đêm không người;
     - khởi động sáng, từ lúc HBD bắt đầu làm ấm hoặc làm mát tới giờ làm;
     - giờ làm có người;
     - giờ làm không người, gồm ngày nghỉ và phòng trống;
     - cuối ca.
   - **Khí hậu:** 6 khí hậu của dev.

   Mỗi ô báo phần trăm của tổng điểm và điểm tuyệt đối.
3. **Ước tính trần cho từng ô.** Trần là mức giảm điểm tối đa nếu ô đó lý tưởng. Ví dụ:
   - tiện nghi giờ làm về 0;
   - năng lượng đêm về mức tối thiểu khi tắt hết, nhưng vẫn phải trả chi phí khởi động lại được đo trong cùng lượt;
   - quạt về mức cần cho tải thực tế.

   Nêu rõ giả định của từng trần. Đây là cận trên lạc quan, không phải mức đạt được.
4. **Chẩn đoán tiện nghi.** Với phần phạt tiện nghi lớn nhất, xác định:
   - phía nóng hay phía lạnh;
   - tập trung ở vài phòng hay rải đều;
   - xảy ra khi van hoặc áp suất đã bão hòa (thiếu công suất), hay khi còn dư công suất (dự báo hoặc điều phối sai).

   Đây là căn cứ để quyết định có làm Ridge sửa sai số dự báo hay không.
5. **Phân loại hướng tiếp theo.** Đối chiếu bảng với các hướng đang chờ:
   - Ridge sửa sai số dự báo;
   - CMA-ES lượt 3 với cửa sổ 7–10 ngày, ràng buộc tiện nghi và ít tham số;
   - học nấc áp suất AHU.

   Hướng có trần ≥ 1% tổng điểm dev được ghi là "đáng thử". Hướng có trần < 0,3% được ghi là "dừng". Đề xuất thứ tự, kèm lý do bằng số.
6. **Ghi kết quả** vào `reports/energy/score_budget_v7.md`: bảng, 1–2 biểu đồ PNG lưu cạnh báo cáo, và kết luận. Thêm một dòng tóm tắt kèm liên kết vào mục 8 của `docs/score_improvement_plan.md`.

## Ràng buộc

- **Không nộp Kaggle, không đọc hay in `kaggle_api.txt`.**
- **Policy chỉ dùng quan sát và metadata của lượt hiện tại.**
  - Không giữ trạng thái giữa các kịch bản.
  - Không so thời tiết với dữ liệu ngoài.
  - Không tái tạo lịch người.
  - Không hạ phòng xuống dưới 0 °C.
- **Không sửa `starter-kit/`.** Không dùng seed 17321. Không chấm D5.
- Không ghi đè kết quả hay notebook đã khóa (v3, v4, v6_rule, v6_ml).
- **Git:**
  - commit lên `main` sau khi xong mỗi việc;
  - chọn tệp theo danh sách cho phép như `docs/codex_prompt_merge_main.md`;
  - quét bí mật trước khi commit;
  - không `--force`;
  - không commit `experiments/**` (trừ manifest nhỏ được phép), `Tham_khao/`, `.agents/`.
- **Báo cáo trung thực:** nêu cỡ mẫu và khoảng bootstrap. Nói rõ khi mức chênh nằm trong sai số làm tròn của Kaggle (khoảng 0,1%).

## Kết quả cần trả về

1. **v7:**
   - kiểm tra khớp từng byte, số bước hai lớp chồng nhau;
   - screen và dev so với v4 và v6_preflush;
   - quyết định, đường dẫn notebook và SHA-256.
2. **Bảng phân rã:**
   - 3 ô lớn nhất, 3 ô có trần lớn nhất;
   - chẩn đoán tiện nghi (thiếu công suất hay dự báo sai);
   - thứ tự đề xuất cho các hướng tiếp theo.

## Tự kiểm tra trước khi báo xong

- [ ] v6_preflush khớp từng byte với `v6_rule.ipynb`.
- [ ] v7 khớp v4 khi tắt làm mát sớm, và khớp v6_preflush khi tắt lớp bước cuối.
- [ ] Dev chỉ chấm một lần cho mỗi bản. Kết quả v4 lấy từ bản đã lưu và có kiểm tra provenance.
- [ ] Tổng các ô trong bảng phân rã bằng tổng điểm, sai số < 1e-9.
- [ ] `docs/VERSIONS.md` sinh lại không lỗi.
