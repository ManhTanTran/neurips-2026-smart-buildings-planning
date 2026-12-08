# P2.2 — Báo cáo thực thi baseline reproducible

## Phạm vi

- Run ID: `baseline-reference-30x8640-v1`
- Manifest: `experiments/baselines/baseline-reference-30x8640-v1/manifest.json`
- SHA-256 manifest: `4259282cc0d4a3d658769f41a2a48c87c5b97e006463b35b13be79bb84019cfd`
- Starter kit: commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`, branch `codex/local-dev`.
- Policies: `bang_bang`, `fixed_setpoint`, `pid`, `pid_water`, `transfer`.
- Scenario pairing: dùng đúng 30 cặp `building/weather` trong manifest. Không tạo tích Descartes giữa mọi building và weather strip.
- Horizon: 8.640 control steps/episode; 150 episode, tương đương 1.296.000 control steps.

## Môi trường thực thi

- Python 3.12.13, uv 0.11.0; đồng bộ 58 package từ lockfile và 22 direct dependency pins, không nâng dependency tùy ý.
- Môi trường đặt ngoài source tại `%TEMP%\smart-buildings-baseline-ref-v1-env`.
- Lệnh đồng bộ:

  ```powershell
  uv sync --project starter-kit --python 3.12.13 --frozen --no-install-project
  ```

- Lệnh chạy runner:

  ```powershell
  $env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
  uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/run_reference.py --workers 3
  ```

Runner giữ mỗi scenario pair trong staging riêng và chỉ promote nhóm sau khi đủ năm policy. Run status có khả năng resume và không xem attempt thiếu là episode hoàn tất.

## Smoke test và pilot

- Smoke được chạy riêng tại `experiments/baselines/baseline-reference-30x8640-v1-smoke/`: 2 cặp đại diện nóng/lạnh × 5 policy, 288 bước. Cả 10 summary hợp lệ, reward hữu hạn, CSV đủ 288 hàng; validator smoke pass. Không so sánh/chấm điểm smoke với full episode.
- Pilot được chạy riêng tại `experiments/baselines/baseline-reference-30x8640-v1-pilot/`: 2 full episode × 8.640 bước, runtime 840,22 và 840,20 giây. Evaluator dùng 93,48%/93,26% của một CPU core; peak working set 554,13/554,36 MB; output 20.029.605 bytes. Validator pilot pass.
- Chọn 3 worker trên máy 6 core/12 logical CPU, khoảng 16 GB RAM. Trong full run, RSS evaluator quan sát khoảng 0,4–0,77 GB/process; RAM khả dụng thấp nhất ghi nhận khi polling khoảng 1,7 GB. Đây là sample quan sát, không phải telemetry liên tục. Ổ D: còn khoảng 112,3 GB sau run.
- Trong các lần polling, CPU time của evaluator tăng xấp xỉ cùng tốc độ với wall time (gần một core cho mỗi worker). Không lưu telemetry CPU toàn hệ thống liên tục; số CPU percentage nêu trên là phép đo pilot.

## Kết quả full run

Runner bắt đầu lúc 2026-11-25 22:22:53 và promote scenario cuối lúc 2026-11-26 11:03:44 (Asia/Saigon), tổng wall time **12 giờ 40 phút 51 giây**. Runner kết thúc với trạng thái `completed`.

| Hạng mục | Kết quả |
|---|---:|
| Scenario pair | 30/30 |
| Policy | 5 |
| Episode official hoàn tất | 150/150 |
| Episode official lỗi | 0 |
| Control steps mỗi episode | 8.640 |
| Control steps tổng | 1.296.000 |
| Raw output theo validator | 1.930.303.159 bytes |

Runner ghi trung bình **4.457,7 giây** wall time cho một scenario group chạy đủ năm policy; ngắn nhất 1.975,9 giây, dài nhất 7.294,8 giây. Đây là thời gian nhóm trên một worker, không phải thời gian toàn run.

Từ trường `seconds_per_step` trong từng summary, thời gian trung bình bên trong `tracker.step()` là **869,58 giây/episode** (median 894,45; min 341,24; max 1.527,01). Theo source evaluator, bộ đếm thời gian này chỉ bao quanh `tracker.step()`; nó không gồm policy `get_action`, ghi CSV/JSON hoặc tạo biểu đồ. Vì vậy không đồng nhất giá trị này với wall time tổng của episode. Trong pilot, runtime wall đo trực tiếp cho từng episode là khoảng 14 phút.

## Cấu trúc output

```text
experiments/baselines/baseline-reference-30x8640-v1/
├── manifest.json                 # frozen, không sửa
├── building_<id>/<weather>/      # chỉ các cặp trong manifest
│   └── <policy>/                 # một thư mục cho mỗi policy
│       ├── summary.json
│       ├── timeseries.csv
│       ├── reward_components.csv
│       ├── ahu_log.csv
│       └── biểu đồ PNG do evaluator tạo
├── execution/
│   ├── events.jsonl
│   ├── logs/
│   ├── status.json
│   └── validation.json
└── _staging/                     # giữ nguyên attempt chưa promote
```

Không chạy official scorer trong P2.2; không dùng kết quả hidden test, không train/tune model và không thay đổi simulator, controller hay scoring methodology.

## Validation

Lệnh validator full:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/validate_reference.py --write-json experiments/baselines/baseline-reference-30x8640-v1/execution/validation.json
```

Kết quả trong `execution/validation.json`:

- `passed: true`, `errors: []`.
- 150 summary thực tế đúng 150 episode dự kiến; 0 episode thiếu.
- Mỗi episode có đúng 8.640 bước; không có episode ngoài manifest hoặc đường dẫn trùng.
- Reward values hữu hạn.
- Manifest SHA-256 khớp frozen hash.
- Starter-kit HEAD đúng commit đã audit, working tree sạch, các source hashes khớp.
- Không chạy test suite riêng vì P2.2 không thay đổi source code; validator full là phép kiểm tra chính của task này.

## Gián đoạn và xử lý

Event log ghi một lần OS shutdown lúc 2026-11-25 22:21:59. Có 33 attempt từ lượt trước không được promote: 30 staging attempt không có summary và 3 attempt có 4/5 policy summaries. Các staging này được giữ nguyên, không tính vào official results. Runner được resume lúc 22:22:53; 30 scenario group của lần chạy hoàn tất đều được promote sau validation. Validator cuối xác nhận đúng 150 episode official.

## P2.3–P2.4 completion summary

P2.3's metric and diagnostics are in [the P2.3 report](baseline-reference-30x8640-v1-p2.3.md). P2.4 reconciled all four shipped reference methods against the pinned `starter-kit/baseline_returns.json`; the exact row-level comparison is in [the comparison report](baseline-reference-30x8640-v1-p2.4.md) and the CSV in `baseline-reference-30x8640-v1-p2.4/`.

The frozen manifest remains unchanged (SHA-256 `4259282cc0d4a3d658769f41a2a48c87c5b97e006463b35b13be79bb84019cfd`). Score difference is measured local score minus the score from shipped returns; lower is better.

| Policy | Measured score | Shipped-reference score | Difference | Exact return matches | Max absolute return difference |
|---|---:|---:|---:|---:|---:|
| `bang_bang` | 0.24150 | 0.22520 | +0.01629 | 0/30 | 569.97132869 |
| `fixed_setpoint` | 0.06708 | 0.06592 | +0.00116 | 0/30 | 402.68377170 |
| `pid` | 0.07068 | 0.06736 | +0.00332 | 0/30 | 223.13856280 |
| `pid_water` | 0.05787 | 0.05414 | +0.00373 | 0/30 | 778.50923341 |

The full score is reproducible from the validated run tree using the frozen starter-kit scorer. These results remain local measurements on the public training scenarios, not a hidden evaluation score.

Git history shows `baseline_returns.json` was introduced in the starter-kit base commit and has not been refreshed after later simulator changes. The current reference file is therefore a historical comparator, not an expected byte-for-byte reproduction target; see the P2.4 report for the commit evidence and discrepancy analysis.

## Next task

P2 is complete. The next task is **P3.1 — build an observation-field accessor from runtime metadata**. P3 should use the baseline results as context only; do not tune against hidden-test data.
