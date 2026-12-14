# Điểm Kaggle và biên nhận lịch sử

Phần đầu lấy từ [sổ phiên bản](../../hvac/versions.json). Hai bảng lịch sử bên dưới giữ dữ liệu ngày 10 và 12/12/2026. Những bài chưa xác định được policy chỉ nằm trong bảng gốc.

<!-- simulation:start -->
## Sổ Kaggle theo mã phiên bản

Kế thừa nghĩa là dùng lại điểm của nền đã đối chiếu. Một mã có thể có nhiều bài nộp. Cột nguồn dẫn đến biên nhận hoặc ghi nhận của chủ dự án. Không ghép ID chỉ vì trùng điểm.

| Mã | Nền | Track | Mô tả | Mã bài | Trạng thái | Public | Nguồn |
|---|---|---|---|---|---|---:|---|
| `v0` | — | HVAC | HBD nguyên bản | — | COMPLETE | 0.00953 | [Nguồn](../archive/score_improvement_plan.md) |
| `v1` | v0 | HVAC | Tách HBD thành các module | — | Kế thừa | 0.00953 | [Nguồn](../../reports/versions/v1.md) |
| `v2` | v1 | HVAC | Chốt áp suất làm mát khi trời nóng | — | Chưa có điểm | — | [Nguồn](../../reports/versions/v2.md) |
| `v3` | v2 | HVAC | Bộ tham số CMA-ES g04-06 (15 tham số) | 59547308, 59547304 | COMPLETE | 0.00944 | Bảng gốc bên dưới |
| `v4` | v3 | HVAC | Tắt AHU ở bước cuối ca tiện nghi | 59611528 | COMPLETE | 0.00953 | Bảng gốc bên dưới |
| `v5` | v4 | HVAC | Hạ điểm đặt nước nóng trong giờ cuối khi van còn dư | — | Chưa có điểm | — | [Nguồn](../../reports/versions/v5.md) |
| `v6` | v3 | HVAC | Làm mát sớm theo quy tắc đã chấm Kaggle | 59612289 | COMPLETE | 0.00941 | Bảng gốc bên dưới |
| `v7` | v4 | HVAC | Ghép bước cuối ca và làm mát sớm | — | COMPLETE | 0.00950 | Bảng gốc bên dưới |
| `v8` | v3 | HVAC | Điểm đặt nước nóng 4C theo tải coil | 59613608 | COMPLETE | 0.00944 | Bảng gốc bên dưới |
| `v9` | v3 | HVAC | Áp suất quạt trung gian | 59625098 | COMPLETE | 0.00943 | Bảng gốc bên dưới |
| `v20` | v6 | HVAC | Chốt v6_preflush làm nền cho CMA-ES lượt 3 | — | Chưa có điểm | — | [Nguồn](../../reports/versions/v20.md) |
| `v23c` | v6 | T6 | v23c · 8 hằng số g01-02 | — | COMPLETE | 0.00936 | [Nguồn](../../reports/tracks/t6.json) |
| `v23d` | v6 | T10 | v23d H2 · ngưỡng −5 °C, trễ 4 K | 59853340 | PENDING | — | [Nguồn](../../reports/refactor/dot1.md) |
| `v6_t11` | v6 | T11 | v6 + T11 1,5 K · hồi phục | — | Chưa có điểm | — | [Nguồn](../../reports/tracks/t11_recovery.md) |
| `v23c_t11` | v23c | T11 | v23c + T11 1,5 K | 59840485 | COMPLETE | 0.00934 | [Nguồn](../../reports/refactor/dot1.md) |
| `v23d_t11` | v23d | T10 + T11 | v23d + T11 1,5 K | — | COMPLETE | 0.00936 | Chủ dự án xác nhận bằng ảnh Kaggle · t11_v23d_1p5k · V1 · Public Score |
| `v11` | v6 | T1 | Xung sưởi theo AHU | — | Nghiên cứu | — | [Nguồn](../../reports/tracks/t1.md) |
| `v12` | v6 | T2 | Khởi động từng AHU | — | COMPLETE | 0.00940 | Bảng gốc bên dưới |
| `v15a` | v6 | T5 | Căn chỉnh chi phí | — | Nghiên cứu | — | [Nguồn](../../reports/tracks/t5.md) |
| `v15b` | v6 | T5 | Điều khiển AHU liên tục | — | Nghiên cứu | — | [Nguồn](../../reports/tracks/t5.md) |
| `v15c` | v6 | T5 | Nước nóng theo nhu cầu | — | Nghiên cứu | — | [Nguồn](../../reports/tracks/t5.md) |
| `v15d` | v6 | T5 | Quan sát RLS và prior hình học | — | COMPLETE | 0.00946 | Bảng gốc bên dưới |
| `v15e` | v6 | T5 | Giá trị trữ lạnh | — | Nghiên cứu | — | [Nguồn](../../reports/tracks/t5.md) |
| `v21` | v6 | T8 | Xả gió cuối tuần, nhánh C 11 giờ | — | Chưa nộp | — | [Nguồn](../../reports/tracks/t8.json) |
| `v22` | v6 | T9 | Chọn mức trữ lạnh ban đêm | — | Nghiên cứu | — | [Nguồn](../../reports/tracks/t9.md) |
| `v24` | v6 | T10 | Khung đổi bộ, cần truyền tham số khi dò | — | Nghiên cứu | — | [Nguồn](../../reports/tracks/t10.md) |
| `t11_occupancy` | v6 | T11 | Thử nới biên nóng 0,5 K | — | Nghiên cứu | — | [Nguồn](../../reports/tracks/t11_occupancy.md) |
| `v23c_A` | v23c | dev14 | A | 59854779 | PENDING | — | [Nguồn](../../reports/v23c/kaggle.csv) |
| `v23c_D1` | v23c | dev14 | D1 | 59847507 | COMPLETE | 0.00935 | [Nguồn](../../reports/v23c/kaggle.csv) |
| `early15` | v23c | T14.1 | Early15 | 59849789 | PENDING | — | [Nguồn](../../reports/t14/README.md) |
| `v6ML` | v3 | Pilot | Học thời điểm xả gió | 59612270 | COMPLETE | 0.00941 | Bảng gốc bên dưới |
| `t12_p1` | v23c | T12 | P1 hồi nhiệt theo phòng | — | COMPLETE | 0.00936 | Chủ dự án xác nhận bằng ảnh Kaggle · t12_p1_v23c · Version 1 · Succeeded |
| `v23c_t13_n2` | v23c | T13 | Trữ lạnh theo phòng N2 | 59833911 | COMPLETE | 0.00937 | [Nguồn](../../reports/tracks/t13_submission.json) |
| `t14_lead` | v23c | T14.2 | Học lịch khởi động | — | Ứng viên | — | [Nguồn](../../reports/tracks/t14_2.md) |
| `S21` | v12 | Dò | Lưới áp suất và chi phí theo giờ | — | Chưa nộp | — | Dòng dò · 1223259 |
| `S22` | S21 | Dò | BASE_MARGIN 0.02, MARGIN_SIGMA 1.2 | — | COMPLETE | 0.00937 | Dòng dò · 1223259 |
| `S23` | S22 | Dò | LEAD_HOURS_PER_K 0.065 | — | Chưa nộp | — | Dòng dò · 1223259 |
| `S23b` | S22 | Dò | LEAD_HOURS_PER_K 0.045 | — | COMPLETE | 0.00938 | Dòng dò · 1223259 |
| `S24` | S22 | Dò | LEAD_HOURS_PER_K 0.03 | — | COMPLETE | 0.00937 | Dòng dò · 1223259 |
| `HL` | — | Mốc | Hot Loop | 59258398 | COMPLETE | 0.01001 | Bảng gốc bên dưới |
| `HL_flow` | HL | Pilot | Nhiệt độ gió hồi theo lưu lượng | — | COMPLETE | 0.01002 | [Nguồn](../../reports/controllers/hot_loop_research_methods.md) |
| `Hybrid_P5` | — | Hybrid | Machine learning · phiên bản 2 | 59212572 | COMPLETE | 0.05893 | Bảng gốc bên dưới |
| `P0` | — | ColdTank | Nền nhận biết phòng trống | 59310443 | COMPLETE | 0.00984 | Bảng gốc bên dưới |
| `P6_cold` | P0 | ColdTank | Nhận biết phòng trống trên ColdTank | 59472635 | COMPLETE | 0.00980 | Bảng gốc bên dưới |
| `E4` | v0 | HBD | Biên tiện nghi thích nghi | 59496808 | COMPLETE | 0.00955 | Bảng gốc bên dưới |
| `P6_hbd` | v0 | HBD | Nhận biết phòng trống trên HBD | — | COMPLETE | 0.00954 | [Nguồn](../archive/score_improvement_plan.md) |
| `v10` | v6 | Pilot | Ghép preflush và nước nóng theo tải coil | 59626850 | COMPLETE | 0.00941 | Bảng gốc bên dưới |
| `v23c_B` | v23c | A–H | Phát hiện nguy cơ quá nóng | — | Ứng viên | — | [Nguồn](../../reports/v23c/README.md) |
| `v23c_C` | v23c | A–H | Ước lượng nhiệt từng vùng bằng RLS | — | Ứng viên | — | [Nguồn](../../reports/v23c/README.md) |
| `v23c_E` | v23c | A–H | Giữ sàn nhiệt 5 °C | — | Ứng viên | — | [Nguồn](../../reports/v23c/README.md) |
| `v23c_F_baseline` | v23c | A–H | Đối chứng độ nhạy theo lịch người | — | Chưa có điểm | — | [Nguồn](../../reports/v23c/README.md) |
| `v23c_G` | v23c | A–H | Khởi động sưởi thích ứng | — | Ứng viên | — | [Nguồn](../../reports/v23c/README.md) |
| `v23c_H` | v23c | A–H | Dự báo nhiệt độ ngoài trời | — | Ứng viên | — | [Nguồn](../../reports/v23c/README.md) |
| `v23c_AD` | v23c | A–H | A ghép D1 | — | Ứng viên | — | [Nguồn](../../reports/v23c/README.md) |
| `v23c_ADB` | v23c | A–H | AD ghép B | — | Ứng viên | — | [Nguồn](../../reports/v23c/README.md) |
| `v23c_AM` | v23c | A–H | Điều chỉnh biên dần về 0 | — | Ứng viên | — | [Nguồn](../../reports/v23c/README.md) |

## Dòng dò mô phỏng S21–S24

Nguồn origin/track/v21-v24-tung-ban tại 1223259. Tỷ lệ so với nền thuộc phép đo nội bộ.

| Mã | Notebook | Đo nội bộ | Trạng thái | Public |
|---|---|---|---|---:|
| S21 | [v21_submission.ipynb](../../kaggle_submission/v21_submission.ipynb) | −0,065% so với v12, 6 ca | Chưa nộp | — |
| S22 | [v22_submission.ipynb](../../kaggle_submission/v22_submission.ipynb) | −0,42% so với S21, 8 ca | COMPLETE | 0.00937 |
| S23 | [v23_submission.ipynb](../../kaggle_submission/v23_submission.ipynb) | −1,11% so với S22, 14 ca | Chưa nộp | — |
| S23b | [v23b_submission.ipynb](../../kaggle_submission/v23b_submission.ipynb) | −1,57% so với S22, 14 ca | COMPLETE | 0.00938 |
| S24 | [v24_submission.ipynb](../../kaggle_submission/v24_submission.ipynb) | −1,78% so với S22, 14 ca | COMPLETE | 0.00937 |

<!-- simulation:end -->

## Kết quả nộp Kaggle ngày 10/12/2026

Nguồn là danh sách bài nộp của tài khoản trên Kaggle. Giữ mô tả gốc để đối chiếu các notebook chưa xác định được policy. Điểm thấp hơn tốt hơn.

| Submission ID | Mô tả bài nộp | Trạng thái | Điểm công khai |
|---|---|---|---:|
| 59626850 | v10 PW · bd26e74f7829 | COMPLETE | 0.00941 |
| 59625098 | v9 fan pressure · 098eedc841f3 | COMPLETE | 0.00943 |
| 59613608 | v8 coil hot water · 40decacc6cb3 | COMPLETE | 0.00944 |
| 59612289 | Notebook Smart Buildings v6 rule · Version 2 | COMPLETE | 0.00941 |
| 59612270 | Notebook Smart Buildings v6 ml · Version 2 | COMPLETE | 0.00941 |
| 59611528 | Notebook v4_last_step · Version 1 | COMPLETE | 0.00953 |
| 59594396 | Notebook notebookd0b4ac8ce1 · Version 7 | COMPLETE | 0.00952 |
| 59547308 | Notebook energy-hbd-cma · Version 1 | COMPLETE | 0.00944 |
| 59547304 | Notebook energy-hbd-cma · Version 1 | COMPLETE | 0.00944 |
| 59536219 | — | COMPLETE | 0.00956 |
| 59535133 | Notebook notebookd0b4ac8ce1 · Version 4 | COMPLETE | 0.00954 |
| 59532363 | — | COMPLETE | 0.00956 |
| 59504774 | Notebook notebookd0b4ac8ce1 · Version 2 | COMPLETE | 0.00952 |
| 59496808 | Notebook HBD E4 · Version 2 | COMPLETE | 0.00955 |
| 59496730 | Notebook notebook5d9ba5d2db · Version 1 | COMPLETE | 0.00953 |
| 59496679 | Notebook notebookf0be14a14c · Version 1 | ERROR | — |
| 59496605 | Notebook notebook23a8371d6e · Version 1 | COMPLETE | 0.00954 |
| 59472635 | Occupancy P6 · 74aefed0fb82 | COMPLETE | 0.00980 |
| 59401037 | — | COMPLETE | 0.00987 |
| 59343387 | — | COMPLETE | 0.00986 |
| 59310443 | Notebook Smart Buildings P0 · Version 1 | COMPLETE | 0.00984 |
| 59298066 | Notebook notebook795cfd1571 · Version 2 | COMPLETE | 0.01002 |
| 59260756 | — | COMPLETE | 0.01109 |
| 59259014 | — | COMPLETE | 0.01001 |
| 59258398 | Notebook Hot Loop · Version 1 | COMPLETE | 0.01001 |
| 59212572 | Notebook Machine learning · Version 2 | COMPLETE | 0.05893 |

## Kết quả do chủ dự án báo ngày 12/12/2026

| Notebook | Điểm công khai | Quyết định cho v20 |
|---|---:|---|
| v7 · Tắt cuối ca và làm mát sớm | 0.00950 | Loại lớp tắt cuối ca |
| v12 · Khởi động theo từng AHU | 0.00940 | Hòa theo ngưỡng đã chốt |
| v15d · RLS với prior hình học | 0.00946 | Loại lớp RLS |

[V20](../../reports/versions/v20.md) dùng `v6_preflush`, tương đương notebook `v6_rule` đạt 0.00941, làm nền cho T6.
