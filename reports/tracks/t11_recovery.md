# T11 1,5 K · Kết quả hồi phục trên tám tòa mới

**Dừng T11.** Sau 10 ngày, v6 + T11 giảm **0,0963%** so với v6, thấp hơn ngưỡng 0,2%. T11 đạt điều kiện còn lại khi giảm điểm ở **7/8 ca** so với yêu cầu 6/8. Không chạy v23a + T11, không thử thêm mức nới hay seed.

## Điểm trung bình mỗi bước sau 10 ngày

Điểm thấp hơn tốt hơn. Cột cuối so v6 + T11 với v6. Tỷ lệ chung tính trên tổng điểm của cả tám ca trước khi làm tròn.

| Tòa / thời tiết | v6 | v6 + T11 | v23a gốc | Δ T11 |
|---|---:|---:|---:|---:|
| 1006 · Atlanta 6 | 0,011263421 | 0,011222636 | 0,011169732 | −0,3621% |
| 1015 · Phoenix 5 | 0,032315354 | 0,032311289 | 0,034635605 | −0,0126% |
| 1007 · Singapore 1 | 0,012708223 | 0,012695932 | 0,013754751 | −0,0967% |
| 1021 · Fairbanks 2 | 0,014781683 | 0,014732368 | 0,013890174 | −0,3336% |
| 1022 · Atlanta 3 | 0,004962719 | 0,004951604 | 0,004907240 | −0,2240% |
| 1013 · Phoenix 3 | 0,012339592 | 0,012323019 | 0,012533134 | −0,1343% |
| 1028 · Singapore 4 | 0,023447890 | 0,023455741 | 0,025562386 | +0,0335% |
| 1030 · Fairbanks 1 | 0,032319876 | 0,032307391 | 0,032169727 | −0,0386% |
| **Chung** | **0,018017345** | **0,017999997** | **0,018577844** | **−0,0963%** |

v23a gốc thắng v6 ở 4/8 ca. Điểm gộp cao hơn 3,1109% do phạt tiện nghi tăng, chủ yếu ở Phoenix 5 và Singapore 4. Kết quả trên nhóm tòa tổng hợp này không thay đổi thứ hạng Kaggle public.

## So với hai lần trước

| Nhóm tòa | Seed người | Thời gian | Δ T11 so với v6 | Thắng / hòa / thua |
|---|---:|---:|---:|---:|
| Cũ | 74111 | 6 ngày | −0,2956% | 7 / 1 / 0 |
| Cũ | 74112 | 6 ngày | −0,2832% | 8 / 0 / 0 |
| Mới | 74112 | 6 ngày đầu | −0,2026% | 7 / 0 / 1 |
| Mới | 74112 | 10 ngày | −0,0963% | 7 / 0 / 1 |

## Chi phí hồi phục

Đến 19h thứ Năm, T11 tiết kiệm 0,94259 điểm cộng dồn. Trong 131 giờ sau khi ngừng nới, T11 tốn thêm 0,54291 điểm so với v6, mất **57,6%** phần tiết kiệm và còn lợi 0,39968 điểm.

Riêng 96 giờ kéo dài từ 06h thứ Bảy đến 06h thứ Tư tốn thêm **0,14024 điểm**, tương đương **26,0%** phần tiết kiệm tại mốc 6 ngày. Cuối tuần tiết kiệm 0,00483 điểm, sau đó hai ngày làm việc tốn thêm 0,14507 điểm. Số tòa lệch nhiệt hơn 0,1 K so với v6 giảm từ 4 xuống 1.

Kaggle CPU ngày 13/12/2026 · [v6](https://www.kaggle.com/code/tantranmanh/t11-recovery-v6/versions/1) · [v6 + T11](https://www.kaggle.com/code/tantranmanh/t11-recovery-v6-t11/versions/1) · [v23a](https://www.kaggle.com/code/tantranmanh/t11-recovery-v23a/versions/1). Cùng tám chuỗi thời tiết của lần trước, thay toàn bộ mặt bằng. Đã kiểm tra 24 lượt × 2.880 bước, khớp lịch người và quan sát đầu theo tòa. Không chạy mô phỏng trên máy.
