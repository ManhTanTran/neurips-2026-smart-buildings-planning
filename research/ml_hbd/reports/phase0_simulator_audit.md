# Báo cáo Kiểm toán Phase 0 — Môi trường, Smoke Test HBD & Công thức Simulator

**Ngày lập:** 2026-12-07  
**Mục tiêu Phase 0:** Đồng bộ `starter-kit`, thiết lập môi trường Python 3.12, trích xuất `HeatBalanceDispatchPolicy` (HBD), chạy smoke test theo cặp 288 bước và đối chiếu từng phương trình của simulator với giả định của HBD để làm nền cho **Hướng 3 (ML Prior + Online RLS Observer)** và **Hướng 1 (Value-Guided HBD)**.

---

## 1. Provenance môi trường & `starter-kit`

- **Repository nguồn:** `https://github.com/smart-buildings-2026/starter-kit.git` clone vào `starter-kit/` (bị ignore bởi [.gitignore](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/b2598ab1393a0c5d476dbaf250dd0c52c183cce0/.gitignore), **không sửa bất kỳ file nào trong `starter-kit/`**).
- **Commit `HEAD`:** `1fb75606d12e016463fbc63de704967c5b2bf9d5` (*Mix return air by airflow, not floor area (#3)*) — **trùng khớp hoàn toàn** với mốc đã kiểm toán trong [repository_audit.md](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/b2598ab1393a0c5d476dbaf250dd0c52c183cce0/docs/repository_audit.md), không có sai lệch upstream.
- **Môi trường Python (`.venv`):** Python `3.12.10`, `smart-buildings-competition==0.1.0` (editable), `numpy==2.0.2`, `scipy==1.16.3`, `scikit-learn==1.6.1`, `pandas==2.3.3`, `matplotlib==3.10.0`, `pytest==9.2.0`.
- **Mã HBD trích xuất nguyên văn:** [research/baselines/hbd_policy.py](../research/baselines/hbd_policy.py) (Apache-2.0 từ `nmindui/smartbuildingbynmindui` v2, kèm bản sao giấy phép tại [LICENSE_HBD_APACHE2.txt](../research/baselines/LICENSE_HBD_APACHE2.txt)).

---

## 2. Kiểm tra Metadata & Hình học trên cả 6 tòa nhà huấn luyện

Kết quả trích xuất trực tiếp từ [phase0_smoke_and_audit.py](../research/phase0_smoke_and_audit.py) (lưu tại `experiments/phase0/smoke_summary.json` (ngoài Git)):

| Scenario mẫu | Zone `V` | AHU `K` | Tầng | Obs dim | Cont (`3K+2+2V`) | Disc (`K+1`) | `zone_map` shape | Diện tích thực min–max (m²) | Sai số `_floor_areas()` HBD | `flow_col` norm? |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|
| `building_train_1/atlanta_2` | 39 | 4 | 3 | 352 | 92 | 5 | `(606, 339)` | 59.64 – 345.84 | 0.000 m² (`fallback=False`) | `False` (raw `2.0`) |
| `building_train_2/atlanta_3` | 85 | 9 | 2 | 703 | 199 | 10 | `(624, 422)` | 52.00 – 328.00 | 0.000 m² (`fallback=False`) | `False` (raw `2.0`) |
| `building_train_4/atlanta_5` | 54 | 6 | 3 | 472 | 128 | 7 | `(664, 432)` | 39.00 – 361.76 | 0.000 m² (`fallback=False`) | `False` (raw `2.0`) |
| `building_train_5/atlanta_6` | 79 | 8 | 4 | 652 | 184 | 9 | `(858, 342)` | 34.56 – 207.48 | 0.000 m² (`fallback=False`) | `False` (raw `2.0`) |
| `building_train_7/atlanta_8` | 36 | 4 | 2 | 334 | 86 | 5 | `(458, 279)` | 50.88 – 176.40 | 0.000 m² (`fallback=False`) | `False` (raw `2.0`) |
| `building_train_8/atlanta_1` | 30 | 3 | 2 | 283 | 71 | 4 | `(386, 320)` | 23.56 – 203.04 | 0.000 m² (`fallback=False`) | `False` (raw `2.0`) |

### Hai phát hiện quan trọng từ kiểm tra metadata:
1. **`num_occupants` và `occupancy_normalization_constant`:**
   - Trong [environment.py](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/environment/environment.py#L627) và [environment.py#L1348-L1349](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/environment/environment.py#L1348-L1349), observation chuẩn hóa bằng thuộc tính công khai `self.occupancy_normalization_constant` (mặc định `0.0`).
   - Trong [evaluate.py#L703](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/evaluate.py#L703) và [run_environment.py#L123](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/run_environment.py#L123), code đặt `env._occupancy_normalization_constant = 125.0` (thuộc tính private không được `environment.py` đọc), nên khi chạy local `obs[num_occupants]` trả về **số người nguyên thô**.
   - **Cảnh báo rủi ro:** Kiểm tra thực nghiệm cho thấy nếu môi trường chấm bài đặt đúng `env.occupancy_normalization_constant = 125.0`, giá trị `obs[num_occupants]` sẽ là `(-0.99206...)` (số thực âm không nguyên), làm `HBD._sense()` kích hoạt `sense_dead = True` trên **6/6 tòa nhà** và tắt hoàn toàn lớp nhận diện phòng trống!
2. **`flow_col` và các cảm biến AHU trong `config.gin`:**
   - Do [building_train_8/atlanta_1/config.gin#L426-L456](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/training_scenarios/building_train_8/atlanta_1/config.gin#L426-L456) chỉ chuẩn hóa theo tên chính xác nên `supply_air_flowrate_setpoint` (`2.0 m³/s`) và các trường có tiền tố `ahs_ahu_N_*` không bị Z-score hóa.

---

## 3. Kết quả Smoke Test theo cặp (288 bước = 1 ngày, occupancy seed `72001`)

> **Lưu ý:** Kết quả dưới đây là **smoke test 288 bước** (đặc biệt `atlanta_1` bắt đầu ngày `2023-01-22` Chủ Nhật nên occupancy = 0 cả ngày) — chỉ dùng để kiểm tra giao diện, biên action và tốc độ, **không** dùng để xếp hạng hay so sánh với baseline 8.640 bước.

| Scenario | Policy | Mean \|reward\| (288 bước) | Comfort (`0.6`) | Energy (`0.2`) | Carbon (`0.2`) | Tỷ trọng 05–07h | Wall time | Policy ms/step | Guarded steps |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `building_train_8/atlanta_1` | `pid_water` | 0.003102 | -0.5920 | -0.1070 | -0.1944 | 74.26% | 9.89 s | 0.247 ms | — |
| `building_train_8/atlanta_1` | `hbd` | 0.002891 (**-6.81%**) | 0.0000 | -0.2462 | -0.5864 | 99.95% | 9.35 s | 0.569 ms | **0** |
| `building_train_8/phoenix_4` | `pid_water` | 0.007493 | -0.1272 | -1.6535 | -0.3774 | 8.99% (19–24h: 39.68%) | 9.64 s | 0.254 ms | — |
| `building_train_8/phoenix_4` | `hbd` | 0.001053 (**-85.95%**) | 0.0000 | -0.2488 | -0.0545 | 100.00% | 11.25 s | 0.629 ms | **0** |

- `occupancy_max_diff = 0.0` giữa `pid_water` và `hbd` trên cả hai scenario (khớp quỹ đạo người theo từng bước).
- Tất cả action của HBD đều hợp lệ (`float32` trong `[-1, 1]`, `int32` trong `{0, 1}`, không NaN/Inf, `guarded_steps = 0`).

---

## 4. Đối chiếu từng phương trình: Simulator Source vs Giả định của HBD

| Thành phần | Phương trình thực tế trong Simulator (`starter-kit`) | Giả định / công thức của HBD ([hbd_policy.py](../research/baselines/hbd_policy.py)) | Đánh giá & Hệ quả cho Hướng 3 + Hướng 1 |
|---|---|---|---|
| **Trọng số & đuôi tiện nghi** | `0.6` comfort, `0.2` energy, `0.2` carbon; shortfall tuyến tính tới `w = 5.0 K`, **bậc hai không chặn** `1 + ((dev - 5)/5)^2` khi `dev > 5 K` ([base_setpoint_energy_carbon_reward.py#L106-L118](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/reward/base_setpoint_energy_carbon_reward.py#L106-L118)). | Phạt **tuyến tính cố định** `COMFORT_W_PER_K = 30000.0` theo từng zone-K, không có đuôi bậc hai. | **Lệch lớn:** Trên công thức thực, giá trị quy đổi 1 zone-K tỷ lệ nghịch với `total_occupancy` và tỷ lệ thuận với `K` (`energy_scale`). Với 2 người/zone ở mọi phòng, 1 zone-K chỉ đáng **10.9k–12.1k W gas** (~0.38× của 30k); nhưng cuối ngày khi còn 2–10 người trong tòa, 1 zone-K vọt lên **65.6k–983.6k W gas** (2.2×–32.8× của 30k!). |
| **Giá điện ToU, Carbon & Gas** | Điện ToU ngày thường: `16 / 18 / 20` cents/kWh (0–5 & 19–23h / 6–11h / 12–18h), cuối tuần `16`; carbon điện biến thiên `87.79–104.74 kg/MWh` ([electricity_energy_cost.py#L17-L101](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/reward/electricity_energy_cost.py#L17-L101)). Gas theo tháng `6.69–9.02 $/MMBtu` ([natural_gas_energy_cost.py#L15-L28](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/reward/natural_gas_energy_cost.py#L15-L28)). Mẫu số chuẩn hóa: `80,000*K` (điện), `205,000*K` (gas) ([energy_scale.py#L43-L44](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/reward/energy_scale.py#L43-L44)). | Hằng số tĩnh `ELECTRIC_WEIGHT = 1.9` W gas / W điện. | **Lệch có cấu trúc:** Tỷ giá thực đo biến thiên từ **1.81 đến 2.10** (tháng 1 ngày thường) và **2.05 đến 2.34** (tháng 7 ngày thường). Đặc biệt cao điểm trưa-chiều (12–18h), điện đắt hơn ~15–23% so với `1.9`, củng cố giá trị của *pre-cooling* buổi sáng (Hướng 1). |
| **Quạt & Làm mát AHU** | Quạt hút + xả: `(air_flow + (1 - r)*air_flow) * max(p, 200) / 0.9 = air_flow * (2 - r) * max(p, 200) / 0.9` ([air_handler.py#L383-L399](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/air_handler.py#L383-L399)). Chiller: `air * rho * cp * max(T_mix - T_sup, 0) / 3.5` ([air_handler.py#L340-L364](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/air_handler.py#L340-L364)). Tổng lưu lượng mỗi AHU bị chặn trần **`max_air_flow_rate = 20.0 m³/s`** ([simulator_flexible_floor_plan.py#L351-L364](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/simulator_flexible_floor_plan.py#L351-L364)). | Công thức quạt và chiller giống simulator, nhưng **không mô hình hóa trần `20 m³/s` của AHU** (`supply_air_flow_ratio`). | Công thức chi phí AHU khớp tốt, chỉ cần bổ sung kiểm tra bão hòa lưu lượng AHU khi nhiều zone cùng mở van mạnh (nhất là tòa `K` ít hoặc phòng lớn). |
| **VAV, Coil, Bơm & Nồi hơi** | Hiệu suất coil bị chặn bởi `min(1, water_cap / air_cap)` và trần xả `308.15 K` ([vav.py#L346-L373](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/vav.py#L346-L373)). Bơm tốn điện `flow * 1000 * 9.8 * head / 0.98` ([pump.py#L82-L88](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/pump.py#L82-L88)). Boiler có bình bảo ôn `1.5 m³` (`C = 6.27 MJ/K`) cân bằng năng lượng `C dT/dt = Q_burner - Q_coils - Q_loss` ([boiler.py#L138-L179](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/boiler.py#L138-L179), `apply_heat_draw`). | `COIL_WK` & `water_cap` khớp công thức `Vav` (bỏ qua `header_resistance = 0` và `air_cap` cap ở mức nhỏ). Tuy nhiên HBD **bỏ qua điện bơm HWS và tổn thất bình `Q_loss` / quán tính nạp bình `6.27 MJ/K`**. | Khi tải sưởi thấp, HBD nâng nước lên `332 K` (`350 K` nếu `pressure > 9 bar`) mà không tính tổn thất đứng và điện bơm. Có thể tính đủ chi phí bơm + tổn thất vỏ bình trong Phase 4. |
| **Mô hình nhiệt phòng & Khối nhiệt** | Lưới FDM backward-Euler ([finite_difference_solver.py#L968-L1025](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/finite_difference_solver.py#L968-L1025)): có truyền nhiệt qua **tường ngoài tới `OAT`**, **vách ngăn giữa các phòng kề**, và **nút khối nhiệt nội thất** (`5 W/m²K` trong `config.gin`, nhưng `materials` biến thiên theo từng tòa nhà qua Latin hypercube trong [materials.py#L40-L56](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/utils/materials.py#L40-L56)). | `_step_model` dùng hằng số cứng `MASS_W_PER_M2K = 8.0`, `MASS_RATE = 0.022`, và **không có số hạng `OAT - T_zone` hay phòng kề** (dồn tất cả vào biến trượt `self.load`). | **Cơ sở trực tiếp cho Hướng 3:** Bổ sung số hạng `(OAT - T_zone)` và `(T_neighbor - T_zone)` vào mô hình RLS cùng ML Prior từ đặc trưng hình học (`area`, `ext_perimeter`, `adj`) sẽ khử trễ pha khi thời tiết dốc và thích nghi đúng với `materials` từng tòa. |
| **Bức xạ mặt trời, Người & Tải nội** | **Không có bức xạ mặt trời** trong `SimulatorFlexibleGeometries`. Chỉ có internal gain `10 W/m²` khi `comfort_mode=True` và `2 W/m²` khi standby (`standby_fraction=0.2` → bước nhảy `8 W/m²`), cộng `70 W/người` theo từng phòng ([simulator_flexible_floor_plan.py#L429-L465](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/simulator_flexible_floor_plan.py#L429-L465), [config.gin#L238-L240](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/training_scenarios/building_train_8/atlanta_1/config.gin#L238-L240)). | `PERSON_W = 70.0`, `GAIN_STEP_W_PER_M2 = 8.0`. | Khớp chính xác! Vì không có solar gain nên RLS tuyến tính với `(OAT - T_zone)` và bước nhảy comfort mode sẽ cực kỳ sạch và ít nhiễu hơn kỳ vọng. |
| **Độ trễ quan sát 1 bước** | `execute_step_sim()` cập nhật `vav.zone_air_temperature = v_sensing_temp` **trước khi** giải FDM (`_get_observation()` trả về nhiệt độ **đầu bước `k`**, còn reward chấm theo nhiệt độ **cuối bước `k`**) ([simulator_flexible_floor_plan.py#L306](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/simulator_flexible_floor_plan.py#L306), [environment.py#L1715-L1725](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/environment/environment.py#L1715-L1725)). | HBD nhận thức chính xác độ trễ 1 bước (`self.applied[-2]` cho nhận dạng, `self.applied[-1]` để ngoại suy `estimate` hiện tại). | Rất quan trọng: Khi thu thập dữ liệu & huấn luyện **Hướng 3** và **Hướng 1**, phải căn chỉnh đúng chỉ số `T_obs[k+1]` chính là nhiệt độ cuối bước `k-1` (tức độ trễ 1 bước có chủ đích của environment). |

---

## 5. Kết luận & Sẵn sàng sang Phase 1

- **Trạng thái git kiểm chứng:** `git -C starter-kit status` sạch hoàn toàn; repo gốc chỉ có các file mới/untracked (`.gitignore`, `research/`, `reports/`, và `experiments/` bị ignore).
- **Bài học hành động cho các Phase tiếp theo:**
  1. **Phase 1 (EDA & Splits):** Lưu ý đặt đúng `env.occupancy_normalization_constant = 0.0` (và luôn kiểm tra tính tương thích nếu nền tảng chấm chuẩn hóa theo `125.0`), dùng seed người cố định khác `17321`, chạy full 8.640 bước để đo `pid_water` và `HBD` chuẩn xác.
  2. **Phase 2–3 (Hướng 3):** Mô hình không có solar nhưng có `materials` khác nhau mạnh theo từng tòa (`exterior_cv_conductivity` 0.15–0.55, `interior_mass_cv_density` 10–40) → RLS kèm đặc trưng `(OAT - T_z)` + `(T_nbr - T_z)` + ML Prior hình học từ `zone_map` + Stochastic Risk Margin từ độ bất định $\hat{\sigma}_z$ là cực kỳ phù hợp.
  3. **Phase 4–5 (Hướng 1):** Căn chỉnh `COMFORT_W_PER_K` theo `K` và `1 / total_occupancy` + `ELECTRIC_WEIGHT(hour, dow, month)` trước khi học hàm giá trị tương lai $\lambda_z = \partial V_\theta / \partial T_z$.
