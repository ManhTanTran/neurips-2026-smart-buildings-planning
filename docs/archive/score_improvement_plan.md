# Kế hoạch: các hướng giảm điểm ngoài nhận biết phòng trống

**Ngày lập:** 2026-12-07. **Bản nền từ tối 07/12:** Heat-Balance Dispatch (HBD) với điểm tham chiếu Kaggle **0.00953**. ColdTank P0 đạt **0.00984**. Bản P6 trên ColdTank đạt **0.00980**.

## 1. Điểm đang mất ở đâu

Chạy ColdTank 5 ngày trên `building_train_8`, seed người 72001, ghi công suất từng thiết bị. Script ở `research/energy/breakdown.py`, dữ liệu ở `experiments/energy/breakdown/`.

| Khí hậu | Điểm | Tiện nghi | Chi phí năng lượng | Carbon | Nguồn chính |
|---|---:|---:|---:|---:|---|
| Atlanta | 0.00273 | 5.0% | 33.6% | 61.4% | Gas sưởi |
| Denver | 0.00436 | 1.9% | 79.6% | 18.5% | Điện máy lạnh |
| Fairbanks | 0.01543 | 2.0% | 25.2% | 72.8% | Gas sưởi |
| Phoenix | 0.01001 | 0.8% | 80.6% | 18.6% | Điện máy lạnh |
| Singapore | 0.00646 | 1.2% | 80.1% | 18.7% | Điện máy lạnh |

- **Tiện nghi chỉ chiếm 1–5% điểm.** Gần như toàn bộ điểm là năng lượng. Nhưng không thể nới tiện nghi khi có người: lệch 1 K với mọi người tốn 0.12 mỗi bước, gấp khoảng 10 lần toàn bộ chi phí năng lượng một bước ở Fairbanks.
- **Quạt và bơm không đáng kể.** Điện là máy lạnh, nhiệt là gas cho coil sưởi.
- **Ban đêm và cuối tuần gần như không tốn gì,** vì phòng được để trôi nhiệt tự do. Ở tòa này, Fairbanks lúc 4 giờ sáng vẫn 14.7 °C, chưa chạm sàn 274 K.
- **Khởi động buổi sáng là khoản lớn nhất.** Riêng 5:00–7:00 chiếm 40% điểm ở Fairbanks, 47% ở Atlanta và 20% ở Phoenix. Gas lúc 5 giờ ở Fairbanks là 217 kW, so với khoảng 45 kW buổi trưa.
- **Nồi hơi không có hiệu suất thay đổi theo nhiệt độ nước,** và thất thoát ở bồn rất nhỏ. Gas gần bằng nhiệt cấp cho coil, nên chỉnh nhiệt độ nước nóng không giúp được nhiều.
- **Mỗi AHU luôn lấy ít nhất 30% gió tươi khi chạy,** vì simulator giới hạn hồi gió tối đa 0.7. Khi sưởi lúc trời lạnh, phần gió tươi này cũng phải được sưởi.
- **Giá điện theo giờ gần như không có tác dụng:** chi phí mỗi bước được chia cho chi phí tối đa cùng giờ, nên dời tải sang giờ rẻ hơn không làm điểm giảm.

## 2. Các đội khác đang ở đâu (07/12/2026)

- **Bảng công khai:** hạng 1 đạt 0.00837. Hạng 2 đến 12 dồn quanh 0.00859–0.00865. Đội hạng 2 cho biết đã chạm trần và nghi hạng 1 dùng seed người. Khoảng 0.0086 có vẻ đạt được mà không vi phạm luật, tức tốt hơn ColdTank khoảng 12%. [Thảo luận](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/discussion/763184)
- **Notebook công khai tốt nhất trên simulator mới:** `SmartBuildingbynmindui`, Heat-Balance Dispatch, đạt **0.00953** (Apache-2.0). Controller viết từ đầu, gồm:
  - mô hình cân bằng nhiệt từng phòng, có khối nhiệt chậm;
  - duyệt lưới (áp suất × nhiệt độ cấp × hồi gió 0/0.25/0.5/0.7, hoặc tắt);
  - điện tính gấp 1.9 lần gas;
  - nước nóng 310/332/350 K;
  - nới 10–12 K khi tòa trống;
  - giờ khởi động buổi sáng tự chỉnh theo từng ngày;
  - nhả phòng đã hết người buổi chiều.

  Mã đã chép vào `research/energy/external/heat_balance_dispatch.py`, **chưa chạy**.
- **CtrlX** (một controller công khai, 0.00983): hạ sàn nhiệt khi tòa trống xuống 268 K giúp điểm Kaggle giảm còn 0.00969, Fairbanks giảm 6.5%. Repo `AhmadArchaic/smart-buildings-penalty-audit`.
- **Paper của đội hạng 7** (arXiv 2611.33656, viết cho Round 1). Các thành phần đáng chú ý:
  - mô hình bậc 1 từng phòng, khởi đầu từ bản vẽ mặt bằng rồi cập nhật online bằng RLS;
  - khởi động tối ưu: mô phỏng trước tới giờ làm, chỉ sưởi hết công suất khi chậm thêm 2 bước sẽ trễ;
  - làm mát ban đêm bằng gió ngoài trước những ngày cần làm lạnh;
  - tắt AHU lúc 18:55;
  - biên tiện nghi khoảng 0.27 K, hẹp lại cho phía làm mát sau 9 giờ;
  - điện tính gấp 2 lần gas.

  Bỏ ước lượng nhiễu (disturbance) làm điểm xấu đi 4.5–5.6%.

## 3. Các hướng, theo thứ tự ưu tiên

| # | Hướng | Căn cứ | Kỳ vọng |
|---|---|---|---|
| E1 | Chấm Heat-Balance Dispatch theo cặp với ColdTank | 0.00953 trên Kaggle | Khoảng −3%. Nếu đúng, đổi bản nền |
| E2 | Khởi động buổi sáng dựa trên mô hình | Sáng chiếm 20–47% điểm. Paper và HBD đều có | Vài phần trăm ở khí hậu lạnh |
| E3 | Làm mát ban đêm bằng gió ngoài | Paper | Nhỏ, chỉ khi đêm mát hơn ban ngày |
| E4 | Biên tiện nghi theo nhiễu của từng phòng, hẹp hơn khi ổn định | HBD (0.06 + 2.5σ), paper (0.27 K) | Dưới 1% |
| E5 | Ghép nhận biết phòng trống P6 vào bản nền tốt nhất | P5.2 giảm 0.21% | 0.2–0.5% |
| E6 | Sàn sâu 268 K khi tòa trống | CtrlX −1.4% trên Kaggle | **Chờ luật** (thread 765646). Chỉ có lợi ở kịch bản rất lạnh |

**Không làm:**
- so thời tiết với bộ dữ liệu công khai, hoặc giữ trạng thái giữa các kịch bản (luật chưa rõ, có thể bị loại);
- dùng hoặc tái tạo seed người.

## 4. Cách chấm

1. **Sàng lọc:** 5 khí hậu trên `building_train_8`, 1440 bước, seed 72001, so theo cặp với dữ liệu ColdTank đã ghi. Dùng `research/energy/breakdown.py --policy module:Class` để có cả điểm theo giờ và theo thiết bị.
2. **Xác nhận:** 14 cặp phát triển của P5.1, 30 ngày.
3. **Kiểm tra cuối:** D5 một lần cho ứng viên cuối cùng, như quy tắc ở `occupancy_inference_plan.md`.
4. **Nộp:** đóng gói và nộp chỉ khi chủ dự án đồng ý.

**Điều kiện qua của mỗi hướng:** tốt hơn bản nền hiện tại trên trung bình 5 khí hậu, không khí hậu nào xấu đi quá 1%, và phạt tiện nghi không tăng quá 25% phần tiết kiệm.

## 5. Trạng thái

| Hướng | Trạng thái |
|---|---|
| Phân tích điểm | Xong (mục 1) |
| E1 | HBD giảm 1,849% trên 5 cặp sàng lọc và tăng 0,275% trên 14 cặp phát triển. Chủ dự án chọn HBD theo điểm tham chiếu Kaggle 0.00953. [Sàng lọc](../../reports/energy/e1.md) · [Phát triển](../../reports/energy/e1-dev.md) |
| E2 | Dừng cả hai nhánh HBD sau thử nhanh. Nhánh ColdTank đã thử trước đó tăng 9,545% trên 5 cặp. [Báo cáo nhánh ColdTank](../../reports/energy/e2.md) |
| E3 | HBD dùng gió ngoài chưa kích hoạt trên hai kịch bản thử nhanh |
| E4 | Biên thích nghi HBD gần hòa trên hai kịch bản thử nhanh. Đã nộp bản thử, chờ điểm chủ dự án cung cấp |
| E5 | HBD + P6 giảm 0,46% ở Fairbanks và 1,20% ở Phoenix trong thử nhanh. Đã nộp bản thử, chờ điểm chủ dự án cung cấp |
| E6 | **Bỏ qua.** Thread 765646 chưa có câu trả lời của ban tổ chức ngày 07/12/2026. [Báo cáo E6](../../reports/energy/e6.md) |

## 6. Chấm thẳng trên Kaggle (từ 07/12/2026)

Chạy cục bộ quá lâu, nên mỗi phase được đóng gói thành một notebook nộp thẳng. Mỗi notebook là **HBD cộng đúng một lớp**, nên điểm Kaggle so trực tiếp với HBD 0.00953. Lớp nào tốt hơn HBD thì ghép dần lại ở vòng sau.

Script `research/energy/build_phase_notebooks.py` sinh notebook và so lệnh từng byte với policy gốc trên một chuỗi quan sát P2. Nhật ký ở `experiments/energy/kaggle_phases.json`.

Trước khi nộp, mỗi lớp được thử nhanh trên 2 kịch bản (`building_train_8`, fairbanks_8 và phoenix_4, 1.440 bước, seed 72001), so với HBD đã ghi ở `experiments/energy/study/screen/hbd`. Lớp nào xấu rõ thì không đóng gói.

| Lớp thêm vào HBD | Fairbanks | Phoenix | Quyết định | Điểm Kaggle |
|---|---:|---:|---|---|
| Không (`energy-hbd.ipynb`, kiểm tra bản sao khớp 0.00953) | — | — | Đã nộp | **0.00953**, khớp bản gốc |
| E5: nhận biết phòng trống P6 (`energy-hbd-p6.ipynb`) | −0.46% | −1.20% | Đã nộp. Không ghép | 0.00954 |
| E4: biên tiện nghi thích nghi (`energy-hbd-e4.ipynb`) | +0.15% | −0.28% | Đã nộp. Không ghép | 0.00955 |
| E2: khởi động muộn nhất theo mô hình | +9.53% | +3.24% | Bỏ. Tiện nghi tăng mạnh | — |
| E2b: đêm lạnh làm ấm 5 giờ, kéo từ từ (ý tưởng từ [cpu_b + occupancy](https://www.kaggle.com/code/vietnguyen1004/smart-buildings-cpu-b-occupancy-explained), `research/energy/kaggle_layers.py`) | +10.70% | 0.00% | Bỏ. Sưởi lâu làm mất nhiệt qua tường nhiều hơn | — |
| E3: làm mát ban đêm bằng gió ngoài | 0.00% | 0.00% | Bỏ. Lớp không kích hoạt | — |

Hai kịch bản chỉ đủ để loại lớp xấu rõ, không đủ để kết luận lớp tốt.

**Lưu ý khi đọc điểm.** Bảng công khai làm tròn 5 chữ số, chênh dưới 0.00003 (khoảng 0.3%) coi như hòa.

**Ý tưởng khác từ cpu_b + occupancy, chưa đóng gói:**
- Tinh chỉnh đồng thời các tham số bằng CMA-ES: bài gốc được +2.47%, nhưng cần chạy cục bộ nhiều.
- Ngày lễ: HBD đã có (0 người sau 1 giờ thì tắt), lợi thêm nhỏ.
- Sàn đêm 265 K: vướng cùng câu hỏi luật với E6.
- Đã thử và thất bại theo tác giả: Q-learning ban đêm, RL dư, RLS nhận dạng lại khi đang điều khiển.

## 7. Điều tra ca Phoenix và chuẩn bị tinh chỉnh

Ca `building_0610/phoenix_7` có phạt tiện nghi tăng từ 0.00005385 lên 0.00109287 khi đổi sang HBD. Giữ cùng kịch bản và seed 71004 để truy theo giờ, từng phòng và lệnh thiết bị. Giữ nguyên mã HBD nguồn để đối chứng.

Điều kiện chốt đã chọn dựa trên cơn quá nhiệt kéo dài và nhiệt độ gió ngoài quan sát được. Trên 14 cặp 30 ngày, điểm ca Phoenix giảm 1,662%, phạt tiện nghi giảm 22,720%. Điểm trung bình giảm 0,185% so với HBD và 13 cặp còn lại đều qua kiểm tra hồi quy. [Báo cáo Phoenix](../../reports/energy/phoenix_comfort.md)

CMA-ES đã chuẩn bị cho 15 tham số, dùng 5 tòa đã sinh từ P2 ở Atlanta, Denver, Fairbanks, Phoenix và Singapore. Mỗi lượt dài 4 ngày với seed người 73001. Tập 14 cặp phát triển dành cho xác nhận bộ tham số đã khóa. Điểm công khai `energy-hbd-p6` là 0.00954 (ngày 08/12/2026), không thấp hơn 0.00953, nên **tinh chỉnh trên HBD**. Hai nhánh đều có thể dùng chốt áp suất đã qua hồi quy.

CMA-ES trên HBD có chốt Phoenix đã hoàn tất 205 lượt huấn luyện. Bộ tham số `g04-06` giảm điểm huấn luyện từ 0.01175707 xuống 0.01154405 (−1,812%). Trên 14 cặp phát triển, bộ tham số đạt 0.00922580, giảm 1,594% so với HBD có chốt Phoenix và 1,506% so với ColdTank. Cả sáu khí hậu đều giảm điểm trung bình. [Báo cáo CMA-ES](../../reports/energy/cma_hbd.md)

Notebook đã được đóng gói cục bộ. Lệnh điều khiển khớp từng byte qua 2.016 bước. [Notebook HBD CMA-ES](../../kaggle_submission/energy-hbd-cma.ipynb)

**Kaggle (09/12/2026): `energy-hbd-cma` đạt 0.00944**, giảm 0.94% so với HBD 0.00953. Đây là bản tốt nhất hiện có. Mức giảm trên Kaggle khoảng một nửa mức đo cục bộ (−1.594% so với HBD có chốt, khoảng −1.75% so với HBD gốc).

## 8. Kế hoạch ML sau CMA-ES lượt 2

Đối chứng cho thử nghiệm mới là `v4`, điểm dev **0,00921402**. Ứng viên `g05-10` giảm 0,195% trên dev, khoảng bootstrap ghép cặp 95% từ −0,539% đến +0,218%. Phạt tiện nghi tăng bằng 78,71% phần tiết kiệm năng lượng và carbon, vượt mốc 25%. Kết quả này ưu tiên việc sửa sai số nhiệt độ ở những bước dễ vi phạm dải tiện nghi. Điểm Kaggle đã biết của `v3` là 0,00944.

| Ưu tiên | Thử nghiệm | Giả thuyết cần kiểm tra |
|---|---|---|
| 1 | Ridge sửa sai số dự báo nhiệt độ một bước | Giảm sai số khi phòng gần mép dải và giữ hoặc giảm phạt tiện nghi trong vòng kín. |
| 2 | Chỉnh một nhóm nhỏ tham số theo nhiệt độ ngoài trời đo được | Bộ tham số theo ngữ cảnh cải thiện điểm trên nhiều tòa khi so với bộ chung của v4. Chỉ mở nhánh này khi hiệu quả lặp lại giữa các tòa trong cùng miền nhiệt độ. |
| 3 | Hồi quy phân vị cho thời gian khởi động | Giảm năng lượng buổi sáng mà vẫn giữ nhiệt độ trong dải khi có người. Chỉ thử sau khi dữ liệu cho thấy khởi động chiếm phần lớn sai số còn lại. |

Dev v7 đạt 0.00903540. Thứ tự theo trần ước tính: CMA-ES lượt 3, 7–10 ngày, Ridge sửa dự báo, Học nấc áp suất AHU. [Bảng phân rã 14 ca và các giả định](../../reports/energy/score_budget_v7.md)
