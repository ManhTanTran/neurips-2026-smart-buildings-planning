# P1.2 — Runtime Interface Inventory

## Phạm vi và nguồn

Inventory được tạo từ participant-facing metadata trong starter-kit tại commit
`1fb75606d12e016463fbc63de704967c5b2bf9d5`. Script đọc
`reports/eda/data_inventory.json`, chọn động building có ít zone nhất và nhiều
zone nhất trong training set, rồi chọn scenario đầu tiên của mỗi building theo
manifest. Metadata lấy từ `create_building_meta_data()` và `env.action_spec()`;
observation shape được đối chiếu với observation thực tế sau `env.reset()`.

Script gọi helper smoke-test trong `run_environment.py` với 10 bước mỗi
scenario. Trước khi reset và step, metrics output được tắt qua
`env.metrics_path = None`. Script kiểm tra Git status trước và sau lượt chạy;
starter-kit working tree không đổi. Smoke test chỉ xác nhận environment nhận
action hợp lệ, không tạo benchmark hay leaderboard score.

## Tóm tắt interface

| Building được chọn | Scenario | Tầng | AHU (K) | Zone (V) | Observation | Discrete action | Continuous action | Kiểm tra shape |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Ít zone nhất: `building_train_8` | `atlanta_1` | 2 | 3 | 30 | `(283,)`, `float32` | `(4,)`, `int32` | `(71,)`, `float32` | Pass |
| Nhiều zone nhất: `building_train_2` | `atlanta_3` | 2 | 9 | 85 | `(703,)`, `float32` | `(10,)`, `int32` | `(199,)`, `float32` | Pass |

Shape được tính từ topology runtime, không lấy từ constant theo building:

| Building | Discrete: `K + 1` | Runtime | Continuous: `3K + 2 + 2V` | Runtime |
|---|---:|---:|---:|---:|
| `building_train_8` (`K=3`, `V=30`) | 4 | 4 | 71 | 71 |
| `building_train_2` (`K=9`, `V=85`) | 10 | 10 | 199 | 199 |

Action `Box` bounds ở không gian policy là `[-1, 1]` cho continuous (`float32`)
và `[0, 1]` cho discrete (`int32`). Metadata per-action cung cấp dải native và
dải normalized để ánh xạ theo từng index. Inventory JSON chứa toàn bộ
`observation_field_names`, normalization constants, action index groups, action
layout và danh sách zone thuộc từng AHU.

## Kiểm chứng và giới hạn

- Hai smoke test 10 bước hoàn tất. Không ghi hay so sánh thời gian/score; đây
  không phải benchmark hiệu năng.
- Script chạy hai lần với cùng input và cho JSON có SHA-256 giống nhau.
- Inventory ghi Python `3.12.13`, NumPy `2.0.2`, starter-kit commit và xác nhận
  source tree không đổi.
- Docstring trong `transfer_policy.py` ghi 271 observation fields cho
  `building_train_8`, trong khi runtime hiện tại trả về 283 cho
  `building_train_8 / atlanta_1`. Số 352 ghi cho `building_train_1` chưa được
  P1.2 xác minh lại. Không sửa starter-kit; dùng runtime metadata làm nguồn sự
  thật.
- Chỉ hai building ở biên số zone được kiểm tra runtime; chưa kiểm tra cả sáu
  building. Không phân tích floor plan, zone-map payload, schedule hay weather
  window trong P1.2; các phân tích đó ở P1.3.
- Trong checkout này, `run_environment.py` gán `env._metrics_path = None`, trong
  khi `Environment` lưu output path tại `env.metrics_path`. Script P1.2 tắt
  thuộc tính `metrics_path` hiệu lực trước khi gọi smoke helper để tránh ghi
  metrics vào thư mục scenario. Simulator và starter-kit source không bị sửa.

## Tái tạo

Từ workspace root trong PowerShell:

~~~powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-eda-env'
uv sync --project starter-kit --python 3.12 --frozen --no-install-project
uv run --project starter-kit --python 3.12 --frozen --no-sync python research/eda/inspect_interface.py
~~~

Kết quả đầy đủ ở `reports/eda/interface_inventory.json`; hướng dẫn và test tại
`research/eda/README.md` và `tests/eda/test_inspect_interface.py`.
