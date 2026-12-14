# Sổ kết quả HVAC

<!-- Sinh tự động từ hvac/versions.json bằng python -m tools.update_versions. -->

[Tập chấm](#tap-cham) · [Đổi tên](#doi-ten) · [Kaggle](#kaggle) · [SHA-256](#notebook) · [Lịch sử](#lich-su)

## Kết quả chính

> [!NOTE]
> **Bản chính là v23c + T11 1,5 K.** Với bài 59840485, **0.00934** là điểm tốt nhất trong các bản dùng hằng số do nhóm dò.

### Kaggle · Điểm công khai

Điểm càng thấp càng tốt. Cột Δ dùng điểm hiển thị của v6 làm mốc. Các bài có thể được chấm trên những tập con khác nhau.

| Phiên bản | Điểm public ↓ | Δ so với v6 | Bản nền | Mã bài |
|:---|---:|---:|:---|---:|
| **[v23c + T11 1,5 K](../kaggle_submission/t11_v23c_1p5k.ipynb)** | **0.00934** | −0.744% | v23c | 59840485 |
| [v23c + D1](../kaggle_submission/v23c/D1.ipynb) | 0.00935 | −0.638% | v23c | 59847507 |
| [v23c · g01-02](../kaggle_submission/v23c_t6_g01_02.ipynb) | 0.00936 | −0.531% | v6 | — |
| [T12 P1](../kaggle_submission/t12_p1_v23c.ipynb) | 0.00936 | −0.531% | v23c | — |
| [v23d + T11 1,5 K](../kaggle_submission/t11_v23d_1p5k.ipynb) | 0.00936 | −0.531% | v23d | — |
| [v23c + T13-N2](../kaggle_submission/v23c_t13_n2.ipynb) | 0.00937 | −0.425% | v23c | 59833911 |
| [v12](../kaggle_submission/v12_per_ahu_preheat.ipynb) | 0.00940 | −0.106% | v6 | — |
| [v6](../kaggle_submission/v6_rule.ipynb) | 0.00941 | Mốc | v3 | 59612289 |

Tên phiên bản dẫn đến notebook. [Biên nhận Kaggle](experiments/kaggle-results.md) ghi nguồn xác nhận điểm. Bảng chỉ gồm các bản dùng hằng số do nhóm hiệu chỉnh.

<details>
<summary><strong>Chưa có điểm công khai (3)</strong></summary>

| Phiên bản | Nhánh | Mã bài | Trạng thái |
|:---|:---|---:|:---|
| v23d H2 | T10 | 59853340 | Chờ điểm |
| [v23c + A](../kaggle_submission/v23c/A.ipynb) | dev14 | 59854779 | Chờ điểm |
| [Early15](../kaggle_submission/t14_1_v23c_early15.ipynb) | T14.1 | 59849789 | Chờ điểm |

</details>

### K2 · Kiểm thử nội bộ

**v23d + T11 đạt 5/5 tiêu chí** trên 11 ca, mỗi ca 7 ngày. So với H2, bản này thắng 8 ca, hòa 2 và thua 1.

| Phiên bản | Điểm K2 ↓ | Δ so với v6 | Δ so với H2 |
|:---|---:|---:|---:|
| v23d + T11 1,5 K | 0.01021239 | −1.184% | −0.203% |
| v23d H2 | 0.01023318 | −0.983% | Mốc |
| v6 | 0.01033479 | Mốc | +0.993% |

Trong phép thử riêng trên 8 ca kéo dài 10 ngày, mức thay đổi khi thêm T11 vào v6 là **−0.096%**.

<details>
<summary>Nguồn điểm và cách đối chiếu</summary>

- Chủ dự án xác nhận điểm v23c + T11, T12 P1 và v23d + T11 bằng ảnh Kaggle.
- Liên kết v23d + T11 dẫn đến notebook đối chiếu K2. Ảnh xác nhận điểm, chưa xác minh SHA-256 của tệp nộp.
- H2 dùng ngưỡng −5 °C và độ trễ 4 K. Hai notebook cho cùng lệnh điều khiển. Tệp nộp cho bài 59853340 chưa xác định.
- Dấu — nghĩa là chưa xác nhận được mã bài. K2 và Kaggle dùng hai tập chấm riêng.

</details>

<a id="tap-cham"></a>

## Train, phát triển và tập để dành

**Dò tham số T6.** g01-02 đạt 0.0145785855 trên 20 lượt train, -0.754% so với v20 (0.0146894057). Có 4/20 lượt vượt ngưỡng tiện nghi. Điểm train có trọng số này khác điểm nền trong vòng A–H. [Báo cáo T6](../reports/tracks/t6.md).

**A–H trên v23c.** [Train](../reports/v23c/t6/xep_hang.csv) gồm 20 lượt, hai seed, 7 ngày. [Dev_14](../reports/v23c/dev14/ket_qua.csv) gồm 14 cặp, 30 ngày, seed 71004. Δ so với v23c trên cùng tập. F đo độ ổn định của nền. AD, ADB và AM chỉ có kết quả dev ở bảng này.

| Mã | Train | Δ train | Dev_14 | Δ dev | Ca dev vượt ngưỡng tiện nghi | Public |
|---|---:|---:|---:|---:|---:|---:|
| v23c | 0.01456422 | — | 0.00904063 | — | — | 0.00936 |
| v23c_A | 0.01455751 | -0.046% | 0.00891516 | -1.388% | 1 | — |
| v23c_B | 0.01456158 | -0.018% | — | — | — | — |
| v23c_C | 0.01456436 | +0.001% | — | — | — | — |
| v23c_D1 | 0.01455523 | -0.062% | 0.00903466 | -0.066% | 0 | 0.00935 |
| v23c_E | 0.01506387 | +3.431% | — | — | — | — |
| v23c_G | 0.01456422 | +0.000% | — | — | — | — |
| v23c_H | 0.01456422 | +0.000% | — | — | — | — |
| v23c_AD | — | — | 0.00892306 | -1.300% | 1 | — |
| v23c_ADB | — | — | 0.00892245 | -1.307% | 1 | — |
| v23c_AM | — | — | 0.00903682 | -0.042% | 1 | — |

**K2 và hồi phục.** [K2](../reports/tracks/t10_k2p2t11.md) dùng 11 ca, seed 73001. Tòa 1017 và 1011 từng tham gia chọn bộ ấm T6. Hai cột dưới dùng tập và thời lượng khác nhau.

| Bản | K2 · 7 ngày | Hồi phục · 10 ngày | Kaggle public |
|---|---:|---:|---:|
| v6 | 0.01033479 | 0.018017345 | 0.00941 |
| v6_t11 | — | 0.017999997 | — |
| v23d | 0.01023318 | — | — |
| v23d_t11 | 0.01021239 | — | 0.00936 |

[Hồi phục](../reports/tracks/t11_recovery.md) chỉ đo trên nền v6. [Early15](../reports/tracks/t14_1.md) dùng 6 lượt train riêng của T14.1, đạt 0.01618914, -0.0214% so với v23c trên cùng mẫu. T14.2 là một thí nghiệm khác.

## Dòng dò mô phỏng S21–S24

Nguồn origin/track/v21-v24-tung-ban tại 1223259. Tỷ lệ so với nền thuộc phép đo nội bộ.

| Mã | Notebook | Đo nội bộ | Trạng thái | Public |
|---|---|---|---|---:|
| S21 | [v21_submission.ipynb](../kaggle_submission/v21_submission.ipynb) | −0,065% so với v12, 6 ca | Chưa nộp | — |
| S22 | [v22_submission.ipynb](../kaggle_submission/v22_submission.ipynb) | −0,42% so với S21, 8 ca | COMPLETE | 0.00937 |
| S23 | [v23_submission.ipynb](../kaggle_submission/v23_submission.ipynb) | −1,11% so với S22, 14 ca | Chưa nộp | — |
| S23b | [v23b_submission.ipynb](../kaggle_submission/v23b_submission.ipynb) | −1,57% so với S22, 14 ca | COMPLETE | 0.00938 |
| S24 | [v24_submission.ipynb](../kaggle_submission/v24_submission.ipynb) | −1,78% so với S22, 14 ca | COMPLETE | 0.00937 |

<a id="doi-ten"></a>

## Tên cũ và mã tra cứu

Dùng mã ngắn hoặc bí danh track với `hvac.registry.policy_type`. S21–S24 là dòng dò mô phỏng riêng, chỉ có notebook. Tên tệp nộp được giữ nguyên.

| Tên cũ | Lớp theo track | Mã dò | Tệp dò gốc |
|---|---|---|---|
| v21 | T8/v21_weekend_flush | S21 | [v21_submission.ipynb](../kaggle_submission/v21_submission.ipynb) |
| v22 | T9/v22_night_planner | S22 | [v22_submission.ipynb](../kaggle_submission/v22_submission.ipynb) |
| v23 | — | S23 | [v23_submission.ipynb](../kaggle_submission/v23_submission.ipynb) |
| — | — | S23b | [v23b_submission.ipynb](../kaggle_submission/v23b_submission.ipynb) |
| v24 | T10/v24_regime_tuned | S24 | [v24_submission.ipynb](../kaggle_submission/v24_submission.ipynb) |

T8/v21 dùng nhánh C với cửa sổ 11 giờ. T9/v22 cấp mã cho T13. T10/v24 là khung đổi bộ. Dùng v23d để nạp H2. S23b là biến thể của S22.

<a id="kaggle"></a>

## Sổ Kaggle theo mã phiên bản

Kế thừa nghĩa là dùng lại điểm của nền đã đối chiếu. Một mã có thể có nhiều bài nộp. Cột nguồn dẫn đến biên nhận hoặc ghi nhận của chủ dự án. Không ghép ID chỉ vì trùng điểm.

| Mã | Nền | Track | Mô tả | Mã bài | Trạng thái | Public | Nguồn |
|---|---|---|---|---|---|---:|---|
| `v0` | — | HVAC | HBD nguyên bản | — | COMPLETE | 0.00953 | [Nguồn](archive/score_improvement_plan.md) |
| `v1` | v0 | HVAC | Tách HBD thành các module | — | Kế thừa | 0.00953 | [Nguồn](../reports/versions/v1.md) |
| `v2` | v1 | HVAC | Chốt áp suất làm mát khi trời nóng | — | Chưa có điểm | — | [Nguồn](../reports/versions/v2.md) |
| `v3` | v2 | HVAC | Bộ tham số CMA-ES g04-06 (15 tham số) | 59547308, 59547304 | COMPLETE | 0.00944 | [Nguồn](experiments/kaggle-results.md) |
| `v4` | v3 | HVAC | Tắt AHU ở bước cuối ca tiện nghi | 59611528 | COMPLETE | 0.00953 | [Nguồn](experiments/kaggle-results.md) |
| `v5` | v4 | HVAC | Hạ điểm đặt nước nóng trong giờ cuối khi van còn dư | — | Chưa có điểm | — | [Nguồn](../reports/versions/v5.md) |
| `v6` | v3 | HVAC | Làm mát sớm theo quy tắc đã chấm Kaggle | 59612289 | COMPLETE | 0.00941 | [Nguồn](experiments/kaggle-results.md) |
| `v7` | v4 | HVAC | Ghép bước cuối ca và làm mát sớm | — | COMPLETE | 0.00950 | [Nguồn](experiments/kaggle-results.md) |
| `v8` | v3 | HVAC | Điểm đặt nước nóng 4C theo tải coil | 59613608 | COMPLETE | 0.00944 | [Nguồn](experiments/kaggle-results.md) |
| `v9` | v3 | HVAC | Áp suất quạt trung gian | 59625098 | COMPLETE | 0.00943 | [Nguồn](experiments/kaggle-results.md) |
| `v20` | v6 | HVAC | Chốt v6_preflush làm nền cho CMA-ES lượt 3 | — | Chưa có điểm | — | [Nguồn](../reports/versions/v20.md) |
| `v23c` | v6 | T6 | v23c · 8 hằng số g01-02 | — | COMPLETE | 0.00936 | [Nguồn](../reports/tracks/t6.json) |
| `v23d` | v6 | T10 | v23d H2 · ngưỡng −5 °C, trễ 4 K | 59853340 | PENDING | — | [Nguồn](../reports/refactor/dot1.md) |
| `v6_t11` | v6 | T11 | v6 + T11 1,5 K · hồi phục | — | Chưa có điểm | — | [Nguồn](../reports/tracks/t11_recovery.md) |
| `v23c_t11` | v23c | T11 | v23c + T11 1,5 K | 59840485 | COMPLETE | 0.00934 | [Nguồn](../reports/refactor/dot1.md) |
| `v23d_t11` | v23d | T10 + T11 | v23d + T11 1,5 K | — | COMPLETE | 0.00936 | [Nguồn](experiments/kaggle-results.md) |
| `v11` | v6 | T1 | Xung sưởi theo AHU | — | Nghiên cứu | — | [Nguồn](../reports/tracks/t1.md) |
| `v12` | v6 | T2 | Khởi động từng AHU | — | COMPLETE | 0.00940 | [Nguồn](experiments/kaggle-results.md) |
| `v15a` | v6 | T5 | Căn chỉnh chi phí | — | Nghiên cứu | — | [Nguồn](../reports/tracks/t5.md) |
| `v15b` | v6 | T5 | Điều khiển AHU liên tục | — | Nghiên cứu | — | [Nguồn](../reports/tracks/t5.md) |
| `v15c` | v6 | T5 | Nước nóng theo nhu cầu | — | Nghiên cứu | — | [Nguồn](../reports/tracks/t5.md) |
| `v15d` | v6 | T5 | Quan sát RLS và prior hình học | — | COMPLETE | 0.00946 | [Nguồn](experiments/kaggle-results.md) |
| `v15e` | v6 | T5 | Giá trị trữ lạnh | — | Nghiên cứu | — | [Nguồn](../reports/tracks/t5.md) |
| `v21` | v6 | T8 | Xả gió cuối tuần, nhánh C 11 giờ | — | Chưa nộp | — | [Nguồn](../reports/tracks/t8.json) |
| `v22` | v6 | T9 | Chọn mức trữ lạnh ban đêm | — | Nghiên cứu | — | [Nguồn](../reports/tracks/t9.md) |
| `v24` | v6 | T10 | Khung đổi bộ, cần truyền tham số khi dò | — | Nghiên cứu | — | [Nguồn](../reports/tracks/t10.md) |
| `t11_occupancy` | v6 | T11 | Thử nới biên nóng 0,5 K | — | Nghiên cứu | — | [Nguồn](../reports/tracks/t11_occupancy.md) |
| `v23c_A` | v23c | dev14 | A | 59854779 | PENDING | — | [Nguồn](../reports/v23c/kaggle.csv) |
| `v23c_D1` | v23c | dev14 | D1 | 59847507 | COMPLETE | 0.00935 | [Nguồn](../reports/v23c/kaggle.csv) |
| `early15` | v23c | T14.1 | Early15 | 59849789 | PENDING | — | [Nguồn](../reports/t14/README.md) |
| `v6ML` | v3 | Pilot | Học thời điểm xả gió | 59612270 | COMPLETE | 0.00941 | [Nguồn](experiments/kaggle-results.md) |
| `t12_p1` | v23c | T12 | P1 hồi nhiệt theo phòng | — | COMPLETE | 0.00936 | [Nguồn](experiments/kaggle-results.md) |
| `v23c_t13_n2` | v23c | T13 | Trữ lạnh theo phòng N2 | 59833911 | COMPLETE | 0.00937 | [Nguồn](../reports/tracks/t13_submission.json) |
| `t14_lead` | v23c | T14.2 | Học lịch khởi động | — | Ứng viên | — | [Nguồn](../reports/tracks/t14_2.md) |
| `S21` | v12 | Dò | Lưới áp suất và chi phí theo giờ | — | Chưa nộp | — | Dòng dò · 1223259 |
| `S22` | S21 | Dò | BASE_MARGIN 0.02, MARGIN_SIGMA 1.2 | — | COMPLETE | 0.00937 | Dòng dò · 1223259 |
| `S23` | S22 | Dò | LEAD_HOURS_PER_K 0.065 | — | Chưa nộp | — | Dòng dò · 1223259 |
| `S23b` | S22 | Dò | LEAD_HOURS_PER_K 0.045 | — | COMPLETE | 0.00938 | Dòng dò · 1223259 |
| `S24` | S22 | Dò | LEAD_HOURS_PER_K 0.03 | — | COMPLETE | 0.00937 | Dòng dò · 1223259 |
| `HL` | — | Mốc | Hot Loop | 59258398 | COMPLETE | 0.01001 | [Nguồn](experiments/kaggle-results.md) |
| `HL_flow` | HL | Pilot | Nhiệt độ gió hồi theo lưu lượng | — | COMPLETE | 0.01002 | [Nguồn](../reports/controllers/hot_loop_research_methods.md) |
| `Hybrid_P5` | — | Hybrid | Machine learning · phiên bản 2 | 59212572 | COMPLETE | 0.05893 | [Nguồn](experiments/kaggle-results.md) |
| `P0` | — | ColdTank | Nền nhận biết phòng trống | 59310443 | COMPLETE | 0.00984 | [Nguồn](experiments/kaggle-results.md) |
| `P6_cold` | P0 | ColdTank | Nhận biết phòng trống trên ColdTank | 59472635 | COMPLETE | 0.00980 | [Nguồn](experiments/kaggle-results.md) |
| `E4` | v0 | HBD | Biên tiện nghi thích nghi | 59496808 | COMPLETE | 0.00955 | [Nguồn](experiments/kaggle-results.md) |
| `P6_hbd` | v0 | HBD | Nhận biết phòng trống trên HBD | — | COMPLETE | 0.00954 | [Nguồn](archive/score_improvement_plan.md) |
| `v10` | v6 | Pilot | Ghép preflush và nước nóng theo tải coil | 59626850 | COMPLETE | 0.00941 | [Nguồn](experiments/kaggle-results.md) |
| `v23c_B` | v23c | A–H | Phát hiện nguy cơ quá nóng | — | Ứng viên | — | [Nguồn](../reports/v23c/README.md) |
| `v23c_C` | v23c | A–H | Ước lượng nhiệt từng vùng bằng RLS | — | Ứng viên | — | [Nguồn](../reports/v23c/README.md) |
| `v23c_E` | v23c | A–H | Giữ sàn nhiệt 5 °C | — | Ứng viên | — | [Nguồn](../reports/v23c/README.md) |
| `v23c_F_baseline` | v23c | A–H | Đối chứng độ nhạy theo lịch người | — | Chưa có điểm | — | [Nguồn](../reports/v23c/README.md) |
| `v23c_G` | v23c | A–H | Khởi động sưởi thích ứng | — | Ứng viên | — | [Nguồn](../reports/v23c/README.md) |
| `v23c_H` | v23c | A–H | Dự báo nhiệt độ ngoài trời | — | Ứng viên | — | [Nguồn](../reports/v23c/README.md) |
| `v23c_AD` | v23c | A–H | A ghép D1 | — | Ứng viên | — | [Nguồn](../reports/v23c/README.md) |
| `v23c_ADB` | v23c | A–H | AD ghép B | — | Ứng viên | — | [Nguồn](../reports/v23c/README.md) |
| `v23c_AM` | v23c | A–H | Điều chỉnh biên dần về 0 | — | Ứng viên | — | [Nguồn](../reports/v23c/README.md) |

<a id="notebook"></a>

## Notebook và SHA-256

Mã băm tính trên byte gốc. Tệp dựng lại và tệp đối chiếu không chứng minh đã nộp. Hai tệp H2 cùng khớp lệnh. Vị trí W01 chỉ tệp ngoài Git ở checkout chính.

| Mã | Notebook | Vai trò | SHA-256 |
|---|---|---|---|
| `v0` | [energy-hbd.ipynb](../kaggle_submission/energy-hbd.ipynb) | Theo sổ Kaggle | `a0e8d8941abf9238e124f0c6c8004cbfe54f37d11ddd5a74c30098cdad14c35b` |
| `v0` | [v0_baseline.ipynb](../kaggle_submission/v0_baseline.ipynb) | Dựng từ mã Python | `523d6f56958056e4ee35908d6820ff74b5808c13e841a01a81130f040de0ff37` |
| `v1` | [energy-hbd.ipynb](../kaggle_submission/energy-hbd.ipynb) | Kế thừa từ v0 | `a0e8d8941abf9238e124f0c6c8004cbfe54f37d11ddd5a74c30098cdad14c35b` |
| `v1` | [v1_modular.ipynb](../kaggle_submission/v1_modular.ipynb) | Dựng từ mã Python | `267db9bafd13aaace7a150707426cf83b104732393813cd6dd5bb476ac8cadb6` |
| `v2` | [v2_hot_guard.ipynb](../kaggle_submission/v2_hot_guard.ipynb) | Dựng từ mã Python | `f199d2da439f591036fefa1362a4c866d7724dfd92db6c9d9b74bb1215d9edd2` |
| `v3` | [energy-hbd-cma.ipynb](../kaggle_submission/energy-hbd-cma.ipynb) | Theo sổ Kaggle | `46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b` |
| `v3` | [v3_cma.ipynb](../kaggle_submission/v3_cma.ipynb) | Dựng từ mã Python | `d47804bfae9d7968d64a085108f5c2c14751985cdd74fb4918587baf084fd722` |
| `v4` | [v4_last_step.ipynb](../kaggle_submission/v4_last_step.ipynb) | Theo sổ Kaggle | `c08267b472e9d635892d5720ca526073a497f9f732c1bbf8948c67d639df0bca` |
| `v5` | [v5_tank_drain.ipynb](../kaggle_submission/v5_tank_drain.ipynb) | Dựng từ mã Python | `cd57dfb134b6fbe3f84692dca5f0ce02e14f973cfd87aa432d4777c378c85a5b` |
| `v6` | [v6_rule.ipynb](../kaggle_submission/v6_rule.ipynb) | Theo sổ Kaggle | `e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b` |
| `v7` | [v7_last_step_preflush.ipynb](../kaggle_submission/v7_last_step_preflush.ipynb) | Theo sổ Kaggle | `605c4d1c1f63a8d5927f14893c647078b90e6ed6ce4ec0c98fab346c88a32c1d` |
| `v8` | [v8_coil_hot_water.ipynb](../kaggle_submission/v8_coil_hot_water.ipynb) | Theo sổ Kaggle | `40decacc6cb385d5162dccf4696797d9f8bf09b485ebde631c6ebae84e74f7a5` |
| `v9` | [v9_fan_pressure.ipynb](../kaggle_submission/v9_fan_pressure.ipynb) | Theo sổ Kaggle | `098eedc841f399dd4123f4b9d3222099941b2809f86311628cc9283146cf53b6` |
| `v23c` | [v23c_t6_g01_02.ipynb](../kaggle_submission/v23c_t6_g01_02.ipynb) | Theo sổ Kaggle | `e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e` |
| `v23d` | [v23d_h2_locked.ipynb](../kaggle_submission/v23d_h2_locked.ipynb) | H2 khóa, chuẩn so lệnh | `229ad7afcffc78a43970323f9d93d8ddb4bde869d90e09a22272bfec6669d59a` |
| `v23d` | [v23d_t6_warm_t10_cold.ipynb](../kaggle_submission/v23d_t6_warm_t10_cold.ipynb) | H2, cách đóng gói khác | `c2c49747a9ed9e2a3117d0df3a4f6264e1633b79ee51d721a2ab21b82ddf4834` |
| `v6_t11` | [t11_recovery_v6-t11.ipynb](../notebooks/t11_recovery_v6-t11.ipynb) | Phiên CPU đo hồi phục | `6f9952dcbeffc6589d217db4816febd78fbf671a74c52d3c91ee4241f455c1e1` |
| `v23c_t11` | [t11_v23c_1p5k.ipynb](../kaggle_submission/t11_v23c_1p5k.ipynb) | Theo sổ Kaggle | `f95a851a9a762a7c2efa0e226e5133bce73166de7d0910b715c92e666ac0cc03` |
| `v23d_t11` | [t11_v23d_1p5k.ipynb](../kaggle_submission/t11_v23d_1p5k.ipynb) | Đối chiếu tập để dành | `44365cdde1dda463cd8a559ce7283c7dce626a592863735042b1acba4fe7e4ae` |
| `v12` | [v12_per_ahu_preheat.ipynb](../kaggle_submission/v12_per_ahu_preheat.ipynb) | Theo sổ Kaggle | `66cae9d8ee0b5f8333e25c3ea8e396b63f41887bc468a1ff4b9a848930d37b09` |
| `v15d` | [v15d.ipynb](../kaggle_submission/v15d.ipynb) | Theo sổ Kaggle | `bceafdd4e3afe44f5bfbe7c1fc98afb971b423e3ab6e18b4f1327899c857dacc` |
| `v21` | [v21_weekend_flush.ipynb](../kaggle_submission/v21_weekend_flush.ipynb) | Chưa nộp | `6908f6e8a304ec6702291625c796dd700ae930b1c82b24571cd7263651e586b6` |
| `v23c_A` | [A.ipynb](../kaggle_submission/v23c/A.ipynb) | Theo sổ Kaggle | `5bc25e01178105ea6bf28f8c4229785af083080090899c6a63f260f0d4421890` |
| `v23c_D1` | [D1.ipynb](../kaggle_submission/v23c/D1.ipynb) | Theo sổ Kaggle | `201fcd8878a0a09d92b916bfb206d917d721c4f65cc68d49f087ded462b6f74f` |
| `early15` | [t14_1_v23c_early15.ipynb](../kaggle_submission/t14_1_v23c_early15.ipynb) | Theo sổ Kaggle | `098cf614a3817af3d08dd9652da2edd443bf6bb413e4a4ace88366e1c64b8ac9` |
| `v6ML` | [v6_ml.ipynb](../kaggle_submission/v6_ml.ipynb) | Theo sổ Kaggle | `94ce56b7ce6e011606effcbd9d685223bd8b58fbb4379bd681ebbd6b7dc2e94c` |
| `t12_p1` | [t12_p1_v23c.ipynb](../kaggle_submission/t12_p1_v23c.ipynb) | Theo sổ Kaggle | `ac0fa1d7252f603ea342d5d46e124d6aa91e054705daa5d8a84586fda0aa8c60` |
| `v23c_t13_n2` | [v23c_t13_n2.ipynb](../kaggle_submission/v23c_t13_n2.ipynb) | Theo sổ Kaggle | `31d7d5368c289421277ccd058594b9478e4c6cc6caf24da5fff3ac3b98188514` |
| `t14_lead` | [t14_2_lead_candidate.ipynb](../kaggle_submission/t14_2_lead_candidate.ipynb) | Ứng viên | `0f7ad5510da0d74b068e6a64438726c4bed5094656546a39f19e253d01641aff` |
| `S21` | [v21_submission.ipynb](../kaggle_submission/v21_submission.ipynb) | Chưa nộp | `eea73bae074b0b65846dbe3a4836fdf3a27fe5297501450e77f3038a72ca0cf1` |
| `S22` | [v22_submission.ipynb](../kaggle_submission/v22_submission.ipynb) | Theo sổ Kaggle | `2b0348f307f99504c5fd6e83a461aa96e0fbf41c613e3c41cdc3af5dfe6e8dcb` |
| `S23` | [v23_submission.ipynb](../kaggle_submission/v23_submission.ipynb) | Chưa nộp | `8834bade70a1275e1c93d323e1400b540406c2ac2136060bbb82033373d16935` |
| `S23b` | [v23b_submission.ipynb](../kaggle_submission/v23b_submission.ipynb) | Theo sổ Kaggle | `4a2a0293439b44c518139e2e444e455c6a21b568d2cca289f53dfa49c1ffd7c3` |
| `S24` | [v24_submission.ipynb](../kaggle_submission/v24_submission.ipynb) | Theo sổ Kaggle | `ada63d16fc512cb831c781c4f55e8ef19de435bf5d68e72e2c02ae42388c4a48` |
| `HL_flow` | [hot-loop-flow-weighted-return-v1.ipynb](../kaggle_submission/hot-loop-flow-weighted-return-v1.ipynb) | Theo sổ Kaggle | `7a90eab72f4329bee6b54e789aa93d05915f53bd538e3ff56149087fb804ea91` |
| `Hybrid_P5` | `W01/kaggle_submission/machine-learning.ipynb` | Ngoài Git | `de057b5c64d1d9cddf72b2570f2d0e49f4ca0a4f68a38cf3865deffbca45a893` |
| `P0` | [occupancy-p0.ipynb](../kaggle_submission/occupancy-p0.ipynb) | Theo sổ Kaggle | `8710aef996f5fe5577b6a3a3cf8cd7c799c3668140363062789622b5974d44de` |
| `P6_cold` | [occupancy-v1.ipynb](../kaggle_submission/occupancy-v1.ipynb) | Theo sổ Kaggle | `74aefed0fb827ef7ce794f1c6a9684b17dfb587b47953d12c03f932c82e2b196` |
| `E4` | [energy-hbd-e4.ipynb](../kaggle_submission/energy-hbd-e4.ipynb) | Theo sổ Kaggle | `2350a319af9c1c9265aba1198a7d213663cfb1459c16bf8ec25fec5f353ae27b` |
| `P6_hbd` | `W01/kaggle_submission/energy-hbd-p6.ipynb` | Ngoài Git | `d55e232400675f8aa77abfa33cfc148f45a76f4b20f238c6f5732925d489f198` |
| `v10` | [v10_preflush_coil_hot_water.ipynb](../kaggle_submission/v10_preflush_coil_hot_water.ipynb) | Theo sổ Kaggle | `bd26e74f78292708e0f818f25d70ac00ddfae43d4219bb53de20a825bcaa3520` |
| `v23c_B` | [B.ipynb](../kaggle_submission/v23c/B.ipynb) | Ứng viên | `8bfd50ee4843439f9f5305f6c99201ecb70f12bb96ed874d7b484ccc5c93cb11` |
| `v23c_C` | [C.ipynb](../kaggle_submission/v23c/C.ipynb) | Ứng viên | `6958f1a7b78ac7585220e0614a179662b3b1ef04ffba0c60dda66603f7cb1c49` |
| `v23c_E` | [E.ipynb](../kaggle_submission/v23c/E.ipynb) | Ứng viên | `7662838e7dfe4556ac84ed54d30ecdaedcd7822ee48939820e89d9b846a23670` |
| `v23c_F_baseline` | [F_baseline.ipynb](../kaggle_submission/v23c/F_baseline.ipynb) | Chưa có điểm | `84bc11ba809a748c5c57e4d02887bafab98a000b6b5a54d32bf9cd51aee6fdd1` |
| `v23c_G` | [G.ipynb](../kaggle_submission/v23c/G.ipynb) | Ứng viên | `74d5bc7344ba5100330f2e21f35d0fb86d8f9328fa9d7483347746593a5bc3c5` |
| `v23c_H` | [H.ipynb](../kaggle_submission/v23c/H.ipynb) | Ứng viên | `e268130fbf579312c10e227295bba6bb192603f5f83995b13e18d4349379c242` |
| `v23c_AD` | [AD.ipynb](../kaggle_submission/v23c/AD.ipynb) | Ứng viên | `6570a2eb1784dc376991a1f532ab59c6ef6143a826a1e00cfeeea0f952b0bcb7` |
| `v23c_ADB` | [ADB.ipynb](../kaggle_submission/v23c/ADB.ipynb) | Ứng viên | `5ab7dd6b2da16b9904a81f4c624bbd8c8586a9094908461cea92ac61e1ee1ccc` |
| `v23c_AM` | [AM.ipynb](../kaggle_submission/v23c/AM.ipynb) | Ứng viên | `83ebf3cb13cba2ed55f6990425ba124ba07a8987327f302d80cec954c1acc648` |

<a id="lich-su"></a>

## Lịch sử v0–v20

| Bản | Thay đổi | Screen | Δ screen | Dev | Δ dev | Kaggle | Quyết định | Báo cáo |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `v0` | HBD nguyên bản | 0.00765182 | -1.849% | 0.00939262 | +0.275% so với ColdTank | 0.00953 | giữ | [Chi tiết](../reports/versions/v0.md) |
| `v1` | Tách HBD thành các module | 0.00765182 | +0.000% | 0.00939262 | +0.000% so với v0 | 0.00953 | giữ | [Chi tiết](../reports/versions/v1.md) |
| `v2` | Chốt áp suất làm mát khi trời nóng | — | — | 0.00937526 | -0.185% so với v1 | — | giữ | [Chi tiết](../reports/versions/v2.md) |
| `v3` | Bộ tham số CMA-ES g04-06 (15 tham số) | 0.00759552 | — | 0.00922580 | -1.594% so với v2 | 0.00944 | giữ | [Chi tiết](../reports/versions/v3.md) |
| `v4` | Tắt AHU ở bước cuối ca tiện nghi | 0.00757927 | -0.214% | 0.00921402 | -0.128% so với v3 | 0.00953 | giữ | [Chi tiết](../reports/versions/v4.md) |
| `v5` | Hạ điểm đặt nước nóng trong giờ cuối khi van còn dư | 0.00757927 | +0.000% | 0.00921402 | +0.000014% so với v4 | — | loại | [Chi tiết](../reports/versions/v5.md) |
| `v6` | Làm mát sớm theo quy tắc đã chấm Kaggle | 0.00756952 | -0.129% | 0.00904781 | -1.804% so với v4 | 0.00941 | giữ | [Chi tiết](../reports/versions/v6.md) |
| `v7` | Ghép bước cuối ca và làm mát sớm | 0.00755255 | -0.352% | 0.00903540 | -1.939% so với v4 | 0.00950 | loại theo điểm Kaggle public | [Chi tiết](../reports/versions/v7.md) |
| `v8` | Điểm đặt nước nóng 4C theo tải coil | — | — | — | — | 0.00944 | giữ làm đối chiếu | [Chi tiết](../reports/versions/v8.md) |
| `v9` | Áp suất quạt trung gian | — | — | — | — | 0.00943 | giữ làm biến thể v3 | [Chi tiết](../reports/versions/v9.md) |
| `v20` | Chốt v6_preflush làm nền cho CMA-ES lượt 3 | — | — | — | — | — | dùng làm nền T6 | [Chi tiết](../reports/versions/v20.md) |

Screen gồm 5 cặp, 1.440 bước mỗi lượt, seed 72001. Dev gồm 14 cặp, 8.640 bước mỗi lượt, seed 71004. Cột Δ dev ghi rõ đối chứng. Riêng v6 kế thừa v3 nhưng được so với v4 ở cả screen và dev.

## Đã thử và loại

| Nhánh | Kết quả | Kaggle | Nguồn |
| --- | --- | ---: | --- |
| E2 · Khởi động muộn | ColdTank +9.545% trên 5 cặp screen. Biến thể HBD +9.53% ở Fairbanks và +3.24% ở Phoenix trên 2 cặp thử nhanh. | — | [Chi tiết](../reports/energy/e2.md) |
| E2b · Làm ấm từ từ đêm lạnh | Fairbanks +10.70% trên 1 cặp thử nhanh. | — | [Chi tiết](../docs/archive/score_improvement_plan.md) |
| E3 · Làm mát đêm | Không kích hoạt trên 2 cặp thử nhanh. | — | [Chi tiết](../docs/archive/score_improvement_plan.md) |
| E4 · Biên tiện nghi thích nghi | Nộp thử trên Kaggle. | 0.00955 | [Chi tiết](../docs/archive/score_improvement_plan.md) |
| P6 · Nhận biết phòng trống | Nộp thử trên Kaggle. | 0.00954 | [Chi tiết](../docs/archive/score_improvement_plan.md) |

**Tốt nhất trong nhóm v0–v20 được giữ lại** · `v6` đạt **0.00941** trên Kaggle.
