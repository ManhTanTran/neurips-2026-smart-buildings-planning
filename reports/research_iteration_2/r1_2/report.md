# R1.2 — Comfort và reward theo thời gian

**Kết quả: PASS.** Đã đối chiếu 15 trace, mỗi trace đủ 8.640 mốc 5 phút. Timestamp giữa ba nguồn và giữa các controller của cùng kịch bản khớp. Tổng ba phần comfort, năng lượng và carbon có trọng số tái lập reward và điểm lịch sử.

| Phoenix seed | P5 | PID Water | P5 nóng ngoài band (zone·K·h) | PID Water nóng ngoài band (zone·K·h) |
|---|---:|---:|---:|---:|
| 501 | 0.03413 | 0.03177 | 7.694 | 6.092 |
| 502 | 0.05459 | 0.03670 | 4.984 | 3.051 |
| 504 | 0.06487 | 0.04307 | 6.637 | 4.004 |

P5 đồng thời có loss năng lượng cao hơn PID Water ở cả ba ca. Trên seed 502/504, phần comfort chiếm khoảng 71% phần điểm kém hơn. P4 và P5 cho cùng điểm đến năm chữ số ở hai seed này. Cải thiện reheat của P5 chưa giải quyết được vấn đề nóng ở hai ca đó.

Tại Minneapolis trên `building_train_7`, P5 đạt 0.09896 so với PID Water 0.11315. P5 có khoảng 2.031 zone·K·h lạnh ngoài band, PID Water có khoảng 3.753. Fairbanks 1 có loss startup 0.43032 mỗi bước trong giờ đầu của lịch comfort, so với loss toàn tập 0.26866. Hai lượt Fairbanks thiếu trace đối chứng từng bước. Seed 500 chỉ có P5.

Chỉ số degree-hours dùng band từ config và timestamp ghi trong log, với trọng số bằng nhau theo zone trong các bước có comfort mode và occupancy tổng dương. Đây là chỉ số nhiệt độ chẩn đoán. Thành phần comfort chính thức vẫn dùng reward log có trọng số occupancy của simulator. Mixed-zone steps chỉ đánh dấu đồng thời có zone nóng và zone lạnh ở cấp tòa nhà. Trace thiếu command VAV/reheat và áp suất HWS để quy kết saturation. Số lượt mô phỏng mới là 0.

- [Bảng chỉ số](case_metrics.csv)
- Timeline 5 phút (ngoài kho, `reports/research_iteration_2/r1_2/step_metrics.csv.gz`)
