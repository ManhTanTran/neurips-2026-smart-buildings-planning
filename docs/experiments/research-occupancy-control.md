# Giảm tải lạnh buổi chiều ở những phòng v6 bỏ sót

**Đề xuất ngày 13/12/2026** · Giữ v6 Rule làm đối chứng. Khi nhiều người rời tòa, ghi nhận riêng những phòng có tín hiệu nhiệt rõ dù chưa xác định được tất cả các phòng khác. Thử tăng nhẹ giới hạn nhiệt độ phía nóng của các phòng mới xác nhận trống.

**Kết quả đã đo** · Trên bốn ca của hai tòa để riêng, độ phủ phòng trống tăng từ **26,29% lên 41,62%**. Chưa thấy nhận nhầm trong phần tăng thêm. Đây là đánh giá nhận diện trên lệnh v6 đã lưu. Mức thay đổi điểm khi chạy điều khiển vòng kín và điểm Kaggle đều chưa biết.

## Cơ sở chọn hướng này

- [Luồng thử nghiệm trên GitHub](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/docs/FLOW.md) ghi v6 Rule đạt **0.00941**, v12 khởi động từng AHU đạt **0.00940** và thuộc dải hòa của dự án. V7 tắt cuối ca đạt 0.00950, v15d học hệ số nhiệt đạt 0.00946. Mốc có lợi của dự án là **≤ 0.00939**.
- [T1](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/b3616bf761768cbf99c59df0bd19775204ec1e44/reports/tracks/t1.md) không kích hoạt trong 576 bước kiểm tra. [T3](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/de70e93fc9ee9659bca4f954416636869d73563a/reports/tracks/t3.md) không tiết kiệm khi hạ sàn nhiệt đêm. [T7](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/1b2e8d785d3cc0da17f3170aa2bb4384098c87d4/reports/tracks/t7.md) ước tính trần riêng cho bình nước nóng là 0,463% trên năm ca. Phần tải coil nằm ngoài trần đó.
- [T8 cục bộ](../../reports/tracks/t8.md) giảm 0,181% trên ba ca xác nhận, toàn bộ lợi ích ở Denver 6. [T9, cập nhật sau bảng tổng hợp](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/15e4c62f5ea5e328a8a2105f254e75e96db70c18/reports/tracks/t9.md) đã dừng. Chọn mức trữ lạnh tốt nhất sau khi biết kết quả cho trần 0,784% trên 72 đêm, còn bộ lập kế hoạch làm điểm tăng 0,156% khi kiểm định lần lượt trên từng tòa để riêng.
- [T6](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/8c39f0e74eee0907f3540124c07a69183a7cd098/reports/tracks/t6.md) và [T10 cục bộ](../../reports/tracks/t10.md) đang nghiên cứu tham số. Biên nhận T6 thế hệ 1 (ngoài kho, `experiments/energy/cma-v16/813d6f5bf75efe282a13b7526b0fc5ed71bfe6579e26901c2419c71431a12b9a/progress.json`) ghi g01-02 giảm 0,754% điểm train có trọng số, vi phạm giới hạn tiện nghi ở 4 lượt. T10 đã đóng gói hai bộ ấm và lạnh, chưa ghi kết quả chấm trong báo cáo đã đọc.

## Hai phép đo trên log có sẵn

**1. Chi phí trên 14 ca dev của v6.** Dùng log v6 (ngoài kho, `experiments/hvac/study/dev/v6`) gồm 120.960 bước, seed 71004. Điểm trung bình 0.00904781 khớp [báo cáo v6](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/reports/versions/v6.md). Tổng điểm năng lượng và carbon từ 13h đến trước 19h khi tòa còn người bằng **35,01%** tổng điểm toàn kỳ. Tỷ lệ này gồm mọi phòng và thiết bị, kể cả tải cần thiết. V6 thấy tổng người giảm 25.921 lượt và gán được 12.211 lượt cho phòng cụ thể (47,11%). Tỷ lệ này đo việc gán sự kiện, mỗi phòng có thể có nhiều người.

**2. Nhận diện phòng trống.** Phát lại đúng nhánh v6 trong [12 log preflush](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/reports/energy/world_model_preflush.md) với seed 72101. Cả 9.360 bước khớp từng byte lệnh liên tục và rời rạc. Thử các ngưỡng trên tám ca của bốn tòa rồi kiểm tra quy tắc dưới đây trên bốn ca của hai tòa còn lại, theo cách chia sẵn của [manifest](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/experiments/energy/world-model-preflush/manifest.json). Nhãn thật từng phòng chỉ dùng để chấm. Không thay lệnh v6.

Một **lượt phòng** là một phòng trong 5 phút. Độ phủ bằng số lượt trống được nhận diện đúng chia số lượt thực sự trống, từ 13h đến trước 19h khi tòa còn người. Số lượt cộng dồn có tương quan theo thời gian.

| Nhóm | Lượt thực sự trống | V6 đúng | Nhận thêm đúng | Độ phủ v6 → mới | Lượt nhầm v6 / thêm |
|---|---:|---:|---:|---:|---:|
| 8 ca thăm dò | 34.492 | 15.976 | 5.220 | 46,32% → 61,45% | 0 / 0 |
| 4 ca kiểm tra | 24.990 | 6.569 | 3.831 | **26,29% → 41,62%** | 13 / 0 |
| 2 log Phoenix bổ sung | 9.143 | 3.785 | 1.311 | 41,40% → 55,74% | 0 / 0 |

Trong 3.831 lượt nhận thêm đúng, **2.342 lượt** có AHU bật, van gió mở trên sàn 10%, van sưởi đóng, HBD dự báo gió đang lấy nhiệt và toàn tòa có điện lạnh. Riêng p10 Phoenix chỉ có 46/851 lượt như vậy. Điện lạnh đo cho cả tòa nên cần so lệnh cụ thể của từng AHU để biết phần có thể giảm.

Hai log bổ sung lấy từ [thử nghiệm PW](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/reports/energy/preflush_coil_pilot.md) với seed 72001, cùng các tòa 4 và 8 đã thấy ở tập thăm dò. Dùng 822 bước đầu của Phoenix 8 và 2.016 bước của Phoenix 4, dừng trước lệnh đầu tiên lệch v6. Các log preflush ưu tiên buổi sáng có cơ hội làm mát. Tập kiểm tra nhỏ, một seed và hai tòa, chưa đại diện cho các đợt rét. 13 lượt nhầm sẵn có của v6 ở p10 vẫn còn.

## Quy tắc đã phát lại

Ví dụ, tổng người giảm ba. Hai phòng có dấu hiệu rõ của một người vừa đi, còn phòng thứ ba chưa rõ. [Hàm `_sense` của v6](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/hvac/policies/v1_modular/occupancy.py#L33-L82) có thể bỏ cả lượt vì tổng chưa khớp. Bộ đếm bổ sung giữ hai tín hiệu rõ. Chỉ khi số lượt rời phòng tích lũy đạt sức chứa ước tính của phòng thì mới gắn cờ trống.

1. Giữ nguyên bộ đếm v6. Tính `x` từ phần dư nhiệt theo chiều người rời phòng, chia cho độ nhạy và 70 W, trừ trung vị nhóm AHU như v6 rồi chia trung vị mẫu đã học. Mức 1 biểu thị tín hiệu gần bằng một người rời đi.
2. Tại bước `t`, chỉ xét khi `N[t−2] − N[t−1] = m > 0` và v6 không gán được lượt nào. Chỉ xét các phòng còn sức chứa theo bộ đếm và có `|x| < 0,30` ở cả sáu bước trước. Nếu số phòng trong nhóm này đạt `x ≥ 0,50` vượt `m`, bỏ qua lượt đó.
3. Ghi thêm một lượt cho mỗi phòng có `0,85 ≤ x ≤ 1,15` trong nhóm trên. Chỉ đánh dấu mới khi tổng hai bộ đếm đúng bằng sức chứa ước tính và v6 chưa nhả phòng. Xóa bộ đếm phụ khi ngoài khung giờ, hết người, tín hiệu bị vô hiệu hóa hay chưa đủ mẫu. Không dùng lịch người tương lai.

## Tín hiệu nào dùng được?

- **Người có tỏa nhiệt trong mô phỏng.** [Bộ mô phỏng nhận lịch người](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/simulator_building.py#L68-L76) và [cộng nhiệt vào đúng phòng](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/simulator_flexible_floor_plan.py#L420-L475) trước khi cập nhật nhiệt độ. [Mặc định là 70 W/người](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/simulator_flexible_floor_plan.py#L89-L127). Phần dư nhiệt còn chịu ảnh hưởng của tải nền và sai số dự báo HVAC.
- **Cần căn thời gian.** [Tổng người quan sát](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/simulator/simulator_building.py#L320-L329) thuộc 5 phút vừa qua. Khi tổng đổi ở quan sát `t`, [tín hiệu nhiệt xuất hiện từ `t+1`](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/research/occupancy/online.py#L1-L20). Chỉ cập nhật ước lượng sau khi nhận quan sát đó. Trong 12 log, tổng người quan sát ở bước `t` khớp tổng từ nhãn reward ở `t−2` theo chỉ số mảng. Trong [30 cấu hình huấn luyện công khai](https://github.com/smart-buildings-2026/starter-kit/tree/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/training_scenarios), 10 cấu hình gán [1 người/phòng](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/training_scenarios/building_train_7/phoenix_3/config.gin#L270-L288), 20 cấu hình gán [2 người/phòng](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/training_scenarios/building_train_1/fairbanks_1/config.gin#L270-L288). [Metadata cấp cho policy](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/evaluate.py#L449-L469) không cho biết sức chứa này.
- **Người cuối ca có trọng số lớn.** Từ [hàm phạt theo phòng](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/reward/base_setpoint_energy_carbon_reward.py#L105-L118), [cách chuẩn hóa toàn tòa](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/reward/setpoint_energy_carbon_regret.py#L199-L221) và [tham số chấm](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/training_scenarios/building_train_1/fairbanks_1/config.gin#L294-L312), khi còn `N > 0` người, phòng có `n` người và lệch dải tiện nghi `d ≤ 5 K` đóng góp `0,6 × (n/N) × d/5` vào điểm phạt mỗi bước. Trên 5 K, thay `d/5` bằng `1 + ((d−5)/5)²`. Nếu chỉ còn một người, toàn bộ trọng số tiện nghi thuộc về phòng của họ.

## Khoảng trống trong các thử nghiệm

[HBD](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/hvac/policies/v1_modular/occupancy.py#L33-L82) đã dùng phần dư nhiệt và chỉ ghi nhận khi tổng lượt rời phòng khớp số người giảm. [P4.5](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/research/occupancy/online.py#L138-L207) đã phân bổ xác suất chuyển trạng thái và hiệu chỉnh xác suất phòng trống. [Quy tắc chọn phòng](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/research/occupancy/occupancy_policy.py#L76-L86) ước lượng lợi ích theo độ nới và số phòng, rồi chọn giữ hoặc nới một mức cố định.

Trong [pilot v3 + P4.5 mức 3 K](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/reports/energy/v7_occupancy_3k.md), phạt tiện nghi tăng bằng **42,60%** phần tiết kiệm năng lượng và carbon trên hai ca, vượt trần 25%. Riêng Phoenix, hồi phục buổi sáng lấy lại 58,23% phần tiết kiệm buổi chiều. [T4](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/ea3f78e5e21e064c5b2f9ab7379f4a0a7cc40054/reports/tracks/t4.md) chỉ kiểm tra cờ `day_off`, không thấy cờ bật trong bảy log.

## Cơ sở nghiên cứu và giới hạn

| Nguồn gốc | Ý có thể áp dụng | Giới hạn |
|---|---|---|
| [Kjærgaard và cộng sự, DCount, 2018](https://portal.findresearcher.sdu.dk/files/173376065/Thesis.pdf#page=171) | Phân bổ tổng người theo xác suất từng phòng, có xét sức chứa. | Nghiên cứu dùng cảm biến phòng như hồng ngoại hoặc CO₂ và biết sức chứa. Cần kiểm định riêng phần dư nhiệt. |
| [Dobbs & Hencey, 2014](https://doi.org/10.1016/j.enbuild.2014.07.051) | Đưa xác suất có người vào chi phí mất tiện nghi khi dự báo nhiệt độ. | Mô hình một vùng dùng cảm biến chuyển động. Bài thi chấm theo tỷ phần số người. |
| [Wang và cộng sự, PNNL, 2020](https://www.pnnl.gov/publications/performance-simulation-and-analysis-occupancy-based-control-office-buildings-variable) | Dùng hiện diện hoặc số người để điều chỉnh lưu lượng từng hộp VAV. | Thử nghiệm EnergyPlus còn thay đổi chiếu sáng và nhiệt độ đặt. [Bài thi giới hạn độ mở van gió tối thiểu 10%](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/README.md#L23-L42). |

## Phép thử vòng kín đề xuất

- **A** dùng v6 Rule. **B** chỉ nới biên trên thêm **0,5 K** cho phòng mới nhận diện trống khi còn ít nhất 5 người quan sát được, van gió trên sàn và phòng đang cần làm mát. Giữ biên dưới và mọi phòng v6 đã nhả. Mức 0,5 K và ngưỡng 5 người là lựa chọn ban đầu, chưa được tối ưu. Tính lại [lệnh của cả AHU](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/hvac/policies/v1_modular/dispatch.py#L77-L91) để bộ quan sát ghi đúng tác động của lệnh mới. Tín hiệu điều khiển chỉ lấy từ quan sát, metadata và trạng thái nội bộ.
- Chấm cặp cùng tòa, thời tiết và seed trên các ca nóng Atlanta, Phoenix, Singapore. Thêm một ca sưởi để kiểm tra tác dụng phụ. Chọn cả tòa và seed khác với các log trên. So tổng điểm từ 13h đến ít nhất 13h hôm sau, kéo dài nếu còn lệch nhiệt tích. Đo riêng phạt tiện nghi, điện, gas, carbon, số lượt nhầm mới và số bước thực sự đổi lệnh. Dữ liệu người từng phòng chỉ dùng khi chấm, theo [ghi chú về quy tắc cuộc thi](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/f26f181b7d656e3e9071ffb7faae3a7192495bff/reports/occupancy/p6.md).
- Chỉ cân nhắc nộp nếu điểm tổng và phần năng lượng cộng carbon đều giảm sau hồi phục, phạt tiện nghi tăng không quá 25% phần tiết kiệm, và không khí hậu nào xấu đi quá 0,5%. Đây là tiêu chí sàng lọc theo [kế hoạch của repo](../archive/master_plan_2026-12.md). Đổi lệnh có thể làm thay đổi phần dư nhiệt và độ chính xác nhận diện.

<details>
<summary>Mã Python tái lập các phép đo trên log cục bộ</summary>

Chạy từ gốc repo chính với Python 3.12 và NumPy. Dùng bản mã trong `../wt-flow` có cùng cây Git với `main` tại `f26f181` nếu checkout hiện tại thiếu v6. Cần các log NPZ ở worktree tương ứng và starter-kit tại `1fb7560`. Đoạn mã chỉ đọc dữ liệu và in kết quả.

```python
"""Đọc log đã lưu. Chạy từ gốc repo, không khởi động simulator."""
import ast
import json
import re
import sys
from collections import deque
from pathlib import Path

import numpy as np

repo = Path.cwd()
wt = Path.home() / ".codex" / "worktrees"
base = repo if (repo / "hvac/policies/v6_preflush").exists() else repo.parent / "wt-flow"
sys.path.insert(0, str(base))
from hvac.policies.v6_preflush.policy import V6Policy

study = wt / "v7-budget" / repo.name / "experiments/hvac/study/dev"
energy = Path(repo.name) / "experiments/energy"
traces = wt / "world-model-preflush" / energy / "world-model-preflush/traces-v2"
pw = wt / "pw-pilot" / energy / "preflush-coil/run-recovery-confirmed"


def dev():
    rows = []
    for path in sorted((study / "v6").glob("*.npz")):
        with np.load(path) as log:
            assert int(log["steps"]) == 8640 and int(log["seed"]) == 71004
            diag = ast.literal_eval(str(log["policy_diagnostics"]))
            h = log["hour"]
            mask = (h >= 13) & (h < 19) & (log["people"] > 0)
            rows.append([log["score"].sum(), (log["energy"] + log["carbon"])[mask].sum(),
                         diag["occupancy_departures_seen"], diag["occupancy_departures_credited"]])
    assert len(rows) == 14
    total, pm, seen, credited = np.sum(rows, axis=0)
    print("Điểm v6, tỷ trọng chiều, số lượt thấy và gán được",
          total / 120960, pm / total, int(seen), int(credited))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def policy_for(sidecar):
    # Khôi phục metadata công khai từ cấu hình và thứ tự cột trong log.
    name = sidecar["identity"]["case"]["name"]
    folder = repo / "starter-kit/smart_buildings/training_scenarios" / name
    conf = (folder / "config.gin").read_text(encoding="utf-8")
    def field(key):
        return ast.literal_eval(re.search("^" + key + " = (.+)$", conf, re.M).group(1))
    fields = sidecar["action_fields"]
    cols = [s for s in fields if "run_command" not in s]
    def slots(text):
        return [i for i, s in enumerate(cols) if text in s]
    zones = {}
    for i in range(1, len(sidecar["zones"]) + 1):
        v = f"VAV_{i}"
        zones[v] = {k: cols.index(v + "_" + k) for k in
                    ("supply_air_damper_percentage_command", "reheat_valve_percentage_command")}
    norm = {}
    for key in ("zone_air_temperature_sensor", "outside_air_temperature_sensor"):
        prefix = key + r"_normalizer/set_observation_normalization_constants\."
        norm[key] = {k: field(prefix + k) for k in ("sample_mean", "sample_variance")}
    return V6Policy(dict(
        n_continuous_action=len(cols), n_discrete_action=len(fields) - len(cols),
        observation_field_names=sidecar["obs_fields"], observation_normalization_metadata=norm,
        zone_map=np.load(folder / "zone_map.npy"), zone_action_indices=zones,
        ahu_zone_assignments={k: field(k + "_rooms") for k in sidecar["ahus"]},
        temp_indices=slots("supply_air_temperature"), pressure_indices=slots("pressure"),
        water_indices=slots("supply_water_temperature"), recirculation_indices=slots("recirculation"),
        comfort_temp_window=(field("heating_setpoint_day"), field("cooling_setpoint_day"))))


def residual(p):
    if p.innovation is None:
        return np.zeros(p.nz)
    raw = -p.innovation / (p.PERSON_W * p.sensitivity)
    rel = raw - np.median(raw)
    for g in p.members:
        if g.size >= p.OCC_MIN_GROUP:
            rel[g] = raw[g] - np.median(raw[g])
    return rel / (np.median(p.samples) if p.samples else 1.0)


def replay(folder, secondary=None):
    info = read_json(folder / "pair.json")
    arm = info["v6_arm"]
    meta = read_json(folder / (arm + ".json"))
    p = policy_for(meta)
    idx = [meta["zones"].index(z.replace("VAV_", "room_")) for z in p.zones]
    path = secondary if secondary else folder / (arm + ".npz")
    with np.load(path) as d:
        obs, ac, ad = d["observation"], d["continuous"], d["discrete"]
        cooling = d["cooling_w"]
        truth = (d["occupancy"][:, 1:] if secondary else d["zone_occupancy"])[:, idx]
    n = obs[:len(ac), p.count_col]
    assert np.array_equal(n[2:], truth[:-2].sum(axis=1))
    history = deque(maxlen=6)
    shadow = np.zeros(p.nz, dtype=int)
    rows = []
    for i, o in enumerate(obs[:len(ac)]):
        before = p.departures.copy()
        a = p._decide(o)
        if (a["continuous_action"].tobytes() != ac[i].tobytes()
                or a["discrete_action"].tobytes() != ad[i].tobytes()):
            # Từ bước 732, thí nghiệm PW tắt preflush. Dừng ngay khi lệnh lệch.
            if secondary and i >= 732:
                break
            raise ValueError(f"Lệnh lệch ở {path} bước {i}")
        hour = round(12 * p._clock(o)[0]) / 12 % 24
        pm = 13 <= hour < 19
        x = residual(p)
        m = n[i - 2] - n[i - 1] if i >= 2 else 0
        base_free = p.released & pm & (n[i] > 0) & (not p.day_off)
        if not (pm and n[i] > 0 and not p.day_off and not p.sense_dead
                and len(p.samples) >= p.OCC_MIN_SAMPLES):
            shadow.fill(0)
        elif m > 0 and len(history) == 6 and np.array_equal(p.departures, before):
            quiet = np.max(np.abs(history), axis=0) < 0.30
            avail = quiet & (shadow + p.departures < p._capacity())
            if np.count_nonzero(avail & (x >= 0.50)) <= m:
                shadow += avail & (np.abs(x - 1) <= 0.15)
        history.append(x)
        extra = (shadow > 0) & (shadow + p.departures == p._capacity()) & ~base_free

        # Chỉ từ đây mới dùng nhãn và đồng hồ điện để chấm ngoại tuyến.
        vacant = (truth[i] == 0) & pm & (truth[i].sum() > 0)
        g, supply, coil = p.applied[-1][:3]
        possible = ((ac[i, p.damper_slot] > -0.79998) & (ac[i, p.valve_slot] < -0.99998)
                    & (ad[i, p.zone_ahu] > 0) & (g * (p.debug[0] - supply) > coil)
                    & (cooling[i] > 0))
        rows.append([1, vacant.sum(), (base_free & vacant).sum(), (extra & vacant).sum(),
                     (base_free & (truth[i] > 0)).sum(), (extra & (truth[i] > 0)).sum(),
                     (possible & extra & vacant).sum()])
    return np.sum(rows, axis=0)


dev()
print("Tập, bước khớp, trống, v6 đúng, thêm đúng, v6 nhầm, thêm nhầm, thêm có thể giảm gió")
for split in ("train", "validation"):
    samples = [f for f in sorted(traces.glob("p??"))
               if read_json(f / "pair.json")["case"]["split"] == split]
    assert len(samples) == (8 if split == "train" else 4)
    results = [replay(f) for f in samples]
    print(split, np.sum(results, axis=0))
    for f, row in zip(samples, results):
        print(f.name, row)
if pw.exists():
    for f in sorted(pw.glob("*/P.npz")):
        ref = "p06" if "train_4" in f.parent.name else "p01"
        print(f.parent.name, replay(traces / ref, f))
```

</details>
