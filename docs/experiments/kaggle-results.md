# Kết quả nộp Kaggle ngày 10/12/2026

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

## v21–v24: dò lại theo điểm thật trên simulator (13/12/2026)

Simulator: seed 72001, 1440 bước mỗi ca. v23–v24 so với v22 trên 14 ca (8 ca dò + 6 ca giữ lại). Script ở `tools/sim_search/`.

| Notebook | Thay đổi | Simulator | Điểm công khai |
|---|---|---|---:|
| `v21_submission.ipynb` | v12 + lưới áp suất quạt 17 mức + trọng số điện/gas theo giờ | −0.065% so với v12 (6 ca) | chưa nộp |
| `v22_submission.ipynb` | v21 + BASE_MARGIN 0.02, MARGIN_SIGMA 1.2 | −0.42% so với v21, tốt hơn 8/8 ca | 0.00937 |
| `v23_submission.ipynb` | v22 + LEAD_HOURS_PER_K 0.065 | −1.11%, không ca nào xấu đi | chưa nộp |
| `v23b_submission.ipynb` | v22 + LEAD_HOURS_PER_K 0.045 | −1.57%, không ca nào xấu đi | 0.00938 |
| `v24_submission.ipynb` | v22 + LEAD_HOURS_PER_K 0.03 | −1.78%, Fairbanks 2 +0.64% | đang chạy |
