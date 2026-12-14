# T15 · Tích hợp ba ý tưởng từ adaptive MPC v4 vào v23a

Prompt giao cho Codex. Làm đúng Giai đoạn 1 rồi dừng, báo kết quả, chờ chủ dự án quyết định.

## 1. Bối cảnh

- Điểm Kaggle càng thấp càng tốt: v6 0.00941, v23c 0.00936, v23a 0.00931, v23a + T11 1,5 K 0.00930.
- Nguồn ý tưởng: [Duonglt1812/smart-building-competition](https://github.com/Duonglt1812/smart-building-competition/tree/feat/v4-adaptive-mpc), nhánh `feat/v4-adaptive-mpc`, commit `aaec515`, Apache-2.0. Điểm 0.00913 do chủ dự án cung cấp, chưa kiểm chứng.
- Mục tiêu là học ý tưởng. **Tự viết mã trên mô hình nhiệt HBD của nhóm.** Không sao chép hàm, hằng số hay tham số của v4. Báo cáo ghi rõ ý nào lấy cảm hứng từ v4. Nếu buộc phải dùng lại một đoạn mã, dừng và hỏi trước.

## 2. Vì sao chọn ba ý này

| Ý | Bằng chứng trong dữ liệu của nhóm |
|---|---|
| M1 · Làm mát trước giờ mở cửa theo năng lực thiết bị | Trên 8 ca hồi phục, v23a kém v6 3,11%; khung 06–10h chiếm 95,5% chênh lệch, tập trung ở 1015/phoenix_5 và 1028/singapore_4. Bộ `mild` của v23a có `LEAD_HOURS_PER_K = 0`, nên thời gian đón trước không phụ thuộc độ nóng của tòa. `lead_scale` cũng mất tác dụng: 0,1173 giờ × mức trần 4 = 0,47 giờ, luôn thấp hơn `LEAD_MIN_HOURS` 0,83 giờ. Vì vậy bộ ấm luôn bật trước giờ mở cửa khoảng 50 phút |
| M2 · Nhận ra nhiều phòng trống hơn | HBD chỉ ghi nhận khi tổng số phòng khớp đúng số người vừa rời. T11 ghi nhận từng phần, giảm 0,10–0,30% trên nền v6 nhưng chỉ nới phía nóng 1,5 K |
| M3 · So chuỗi lệnh 30 phút, có phương án tắt AHU | HBD chỉ tối ưu bước kế tiếp. Chưa có bằng chứng lợi ích, đây là phép thăm dò |

Không làm các ý sau vì đã có kết quả gần hòa hoặc xấu: chỉnh biên (T14 K1), RLS từng phòng (C, v15d), áp suất quạt trung gian (v9), nước nóng theo tải (v8, trần T7 0,463%), trữ lạnh ban đêm (T9).

## 3. Ràng buộc

- Worktree và nhánh mới `track/t15`. Không đụng worktree khác, không sửa `starter-kit/`, không stash, reset hay push.
- Chỉ chạy simulator trên Kaggle CPU, notebook riêng tư. Không nộp leaderboard. Không in hay ghi lại khóa API.
- Không dùng seed 17321, D5, `eval_suite`, minneapolis_1, 4, 5, 6, 7, 8.
- Policy không giữ trạng thái giữa các kịch bản, không tra thời tiết ngoài, không tái tạo lịch người từ seed, không dùng `MarkerHBD`.
- Số người thật từng phòng chỉ dùng trong nhánh chẩn đoán O, không bao giờ vào bản nộp.
- Chú thích, log và tiêu đề cell bằng tiếng Việt.

## 4. Giai đoạn 1

Nền B0 là v23a trong `kaggle_submission/v23a_regime_full.ipynb`, SHA-256 `c9ccdac6bf2820c5c60090684661b548231643944c6c503047f1e66bcb024d6c`.

Tập: 8 ca recovery, seed 74112, 2.880 bước, gồm 1006/atlanta_6, 1007/singapore_1, 1013/phoenix_3, 1015/phoenix_5, 1021/fairbanks_2, 1022/atlanta_3, 1028/singapore_4, 1030/fairbanks_1. Dùng lại B0 đã có trong `T11-occupancy-recovery/v23a` sau khi kiểm tra SHA-256, quan sát đầu và số người.

| Nhánh | Nội dung | Lượt mới |
|---|---|---:|
| B0 | v23a | 0 |
| M1 | v23a + làm mát theo năng lực | 8 |
| T | v23a + T11 1,5 K, lấy lớp T11 và cách ghép ở `T11-occupancy-recovery/submission/t11_v23a_1p5k.ipynb` | 8 |
| O | v23a, nhả mọi phòng thực sự trống từ 13h đến hết ca. Chỉ để đo trần của M2 | 8 |
| M3 | v23a + chuỗi lệnh 30 phút | 8 |

Tổng 32 lượt, 92.160 bước. Ước tính 4–5 giờ tuần tự, khoảng một nửa với hai tiến trình; đo lại tốc độ ở bước thử gói.

### M1 · Làm mát theo năng lực

Chỉ can thiệp khi: ngày làm việc kế tiếp sắp mở cửa trong tối đa 5 giờ, chưa tới giờ, tòa không có người, v23a chưa bật (`engaged = False`) và không chạy xả gió sớm. Xét riêng từng AHU.

1. Từ `estimate`, dùng `gain`, `load`, `coupling`, `mass` của HBD để mô phỏng từng phòng tới lúc mở cửa. Cập nhật khối nhiệt theo `MASS_RATE` và tính gió hồi theo lưu lượng. Cộng bước tải `mode_step` ở bước đầu tiên sau mở cửa để phòng không nóng lại ngay.
2. Bỏ qua AHU có phòng dự báo cần sưởi lúc mở cửa.
3. Tính công suất làm mát tối đa theo công thức gió hiện có của HBD: gió cấp 285 K, áp suất 2.000 Pa, van mở hết. Tôn trọng trần lưu lượng 20 m³/s mỗi AHU và chỉ lấy 90% công suất.
4. So các thời điểm bắt đầu từ bây giờ tới giờ mở cửa. Với mỗi thời điểm, tìm mức công suất đều nhỏ nhất đưa mọi phòng xuống dưới biên trên đúng giờ. Tính điện quạt, điện lạnh và phần nhiệt rò thêm, rồi chọn phương án rẻ nhất trong các phương án kịp giờ.
5. Nếu phương án rẻ nhất bắt đầu ngay bây giờ, hoặc chờ thêm 2 bước là không kịp, bật AHU với `high` của từng phòng bằng nhiệt độ dự báo ở bước kế tiếp của phương án đó. Chọn lệnh bằng `_dispatch` gốc.
6. Nếu không phương án nào kịp, bật ngay ở mức tối đa hợp lệ.

M1 chỉ được bật **sớm hơn** v23a, không trì hoãn và không đổi `lead_scale`. Khi v23a đã `engaged`, trả quyền hoàn toàn cho nó. Khi M1 không can thiệp, lệnh phải trùng B0.

### O · Trần của nhận biết phòng trống

Phòng được coi là trống nếu hiện không có người và không có ai trở lại trong phần còn lại của ca, theo nhãn thật. Dùng `OCC_RELEASE_COLD` và `OCC_RELEASE_WARM` sẵn có của v23a. Không đổi gì khác. O nhìn trước tương lai, nên chỉ là mức lạc quan của luật nhả này.

Ghi cho B0 và T, so với nhãn thật: số phòng-bước trống, số phòng-bước nhận ra đúng, số nhận nhầm. Nếu log B0 thiếu dữ liệu này thì tính lại từ chuỗi quan sát hoặc ghi rõ là thiếu, không chạy lại B0 chỉ vì mục này.

### M3 · Chuỗi lệnh 30 phút

Chỉ chạy khi có người, trong giờ làm và còn hơn 60 phút tới hết ca. Với mỗi AHU:

1. Tạo tối đa bốn lệnh: tắt; lệnh HBD hiện tại; lệnh HBD tính với biên tiện nghi gốc, không có biên an toàn; lệnh HBD với áp suất giới hạn ở nửa mức hiện tại.
2. Dùng mô hình nhiệt HBD thử mọi chuỗi gồm ba đoạn 1, 2 và 3 bước. Các AHU khác giữ nguyên.
3. Chi phí dùng đúng `ELECTRIC_WEIGHT` và `COMFORT_W_PER_K` của HBD. Phạt tiện nghi tính với biên an toàn hiện tại.
4. Thêm chi phí cuối chuỗi: năng lượng cần để đưa từng phòng từ nhiệt độ cuối về nhiệt độ cuối của chuỗi dùng lệnh HBD, theo chi phí biên của lệnh HBD. Thiếu phần này, phương án tắt sẽ luôn có vẻ rẻ.
5. Chỉ thực thi lệnh đầu của chuỗi tốt nhất, và chỉ khi nó rẻ hơn chuỗi HBD ít nhất 2%. Bước sau tính lại.

`applied` và `last_flow` phải lưu đúng lệnh thực thi, vì bộ ước lượng dùng chúng.

### Kiểm tra trước khi chạy dài

- Mỗi nhánh có công tắc. Khi tắt, lệnh phải trùng B0 qua 576 bước ở 1015/phoenix_5 và 1030/fairbanks_1.
- Kiểm thử ngoại tuyến bằng dữ liệu giả: một và nhiều AHU, cuối tuần, tòa vắng, thiếu cảm biến, cần sưởi và làm mát cùng lúc.
- Kaggle chạy thử 4 bước mỗi ca, kiểm tra đường dẫn, seed và ghi tệp.
- Sau 1 ngày mô phỏng, M1 và M3 phải có lệnh thay đổi ở ít nhất một ca nóng. Nếu không, dừng và báo lý do.
- Không để `get_action` nuốt lỗi: báo lỗi nếu `guarded_steps > 0`.

## 5. Báo cáo và ngưỡng quyết định

Với từng ca và trung bình 8 ca, báo điểm, tiện nghi, năng lượng, carbon so với B0; riêng M1 báo thêm so với v6. Tách các khung 00–06h, 06–10h, 10–13h, 13–19h và 19–24h. Báo số lần can thiệp, kết quả khi bỏ lần lượt từng ca, và sai số dự báo nhiệt độ lúc mở cửa của M1.

| Nhánh | Đi tiếp khi | Nếu không đạt |
|---|---|---|
| M1 | Giảm ≥ 0,5% so với B0, vẫn giảm khi bỏ từng ca, không ca nào tăng quá 0,3% | Dừng, nêu rõ dự báo sai hay thiết bị thiếu công suất |
| M2 | O tốt hơn T ít nhất 0,3% | Giữ T11, không viết bộ nhận biết mới |
| M3 | Giảm ≥ 0,3% so với B0, phạt tiện nghi ăn không quá 35% phần năng lượng và carbon tiết kiệm | Dừng |

Không chỉnh tham số rồi chạy lại trên cùng 8 ca để vượt ngưỡng.

Ghi báo cáo vào `reports/tracks/t15.md`, kèm CSV theo ca và theo giờ. Sau đó **dừng**.

## 6. Giai đoạn 2 · chỉ làm khi được duyệt

1. Nếu O đạt ngưỡng, viết bộ nhận biết mới: gom tín hiệu qua hai bước liên tiếp, cho phép ghi nhận từng phần, và ước lượng sức chứa từng phòng từ tín hiệu người đến buổi sáng. Nhận nhầm phòng còn người phải dưới 1% số phòng-bước được nhả.
2. Ghép các phần đạt ngưỡng với T11, đo từng phần và bản ghép trên 10 ca T6, seed 73001 và 73002, 2.016 bước. Bản ghép phải giảm ≥ 0,5% so với v23a + T11 và đúng chiều ở cả hai seed.
3. Đóng gói notebook, đối chiếu lệnh, rồi chờ chủ dự án nộp. Trên Kaggle, ≤ 0.00928 là có lợi, 0.00929–0.00931 là hòa.
