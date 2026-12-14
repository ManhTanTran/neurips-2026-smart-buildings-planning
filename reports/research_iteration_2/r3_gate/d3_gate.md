# R3.2 — Kết quả kiểm định D3

**STOP tại gate D3.** PI có anti-windup giảm điểm trung bình 10,92% so với Hybrid P5, nhưng P90 tăng 10,00%, vượt mức tăng tối đa 5%. D4 đã hoàn tất 18 ca với ba controller và PI qua cả hai đối chứng. Điều kiện chọn controller cần qua cả D3 và D4 nên R3 giữ Hybrid P5.

Đã xác minh toàn bộ 90 lượt trên 30 ca. Mỗi lượt chạy 8.640 bước. Điểm thấp hơn là tốt hơn.

| Controller | Trung bình | Trung vị | P90 theo ca | Ca xấu nhất |
|---|---:|---:|---:|---:|
| Hybrid P5 | 0,051265 | 0,050802 | 0,062618 | 0,104296 |
| P theo zone | 0,053382 | 0,051881 | 0,070696 | 0,115770 |
| PI có anti-windup | 0,045664 | 0,039466 | 0,068882 | 0,114331 |

| Đối chứng của PI | Điểm trung bình, cần giảm ≥5% | P90, cho phép tăng ≤5% | Ca xấu nhất, cho phép tăng ≤10% | Gate D3 |
|---|---:|---:|---:|---|
| Hybrid P5 | −10,92% | **+10,00%** | +9,62% | STOP |
| P theo zone | −14,46% | −2,57% | −1,24% | PASS |

Khoảng bootstrap 95% theo cụm tòa nhà cho mức chênh điểm trung bình PI trừ Hybrid P5 là từ −0,00784 đến −0,00330. Ngưỡng P90 vẫn áp dụng độc lập với kết quả trung bình.

| Thời tiết | Số ca | Hybrid P5 | P theo zone | PI có anti-windup | PI so với P5 |
|---|---:|---:|---:|---:|---:|
| Denver | 10 | 0,05846 | 0,06481 | 0,06319 | +8,10% |
| Phoenix | 10 | 0,04778 | 0,04778 | 0,03700 | −22,57% |
| Minneapolis | 10 | 0,04756 | 0,04755 | 0,03680 | −22,61% |

Trên nhóm Denver, thành phần tiện nghi giảm từ 0,02839 xuống 0,02729, trong khi chi phí năng lượng tăng từ 0,01141 lên 0,01382 và carbon tăng từ 0,01865 lên 0,02208. Ca xấu nhất của cả ba controller là `building_0722/denver_1`.

[Kết quả, checksum và phép so sánh từng cặp](d3_gate.json) · [Kết quả D4](d4_progress.md) · [Thành phần điểm và đảo chiều AHU ở D4](d4_diagnostics.json) · Manifest D4 (ngoài kho, `experiments/research-iteration-2/r3/d4/manifest.json`)
