# Quyết định Chat 2 về trần preflush 31 bước/AHU

**Dừng trần 31 bước/AHU và giữ v6 Rule chạy đủ.** Trên năm buổi train, trần làm điểm tích lũy tăng **0,005863 (+0,0461%)** và làm một buổi Phoenix vượt dung sai tiện nghi. Chọn nhánh tốt nhất sau khi đã biết kết quả cũng tiết kiệm **0 điểm** trên tập này. Tòa 2 và 5 vẫn dành cho xác nhận. [Phiếu thử nghiệm](../../docs/experiments/v6-preflush-duration.md) · [Kết quả máy đọc](../../experiments/energy/v6-preflush-rule/results.json).

## Điểm và tiện nghi

Dùng đúng năm cặp tại GitHub `main` commit `9634a12`, với trần và giới hạn tiện nghi đã khóa. Với ba ca đổi lệnh, cộng điểm từ quyết định tới hồi phục chung lúc 06:00 ngày sau. Hai ca có trace giống từng byte dùng cùng cửa sổ đã ghi tới hạn và đóng góp Δ bằng 0. Không có cặp đổi lệnh bị kiểm duyệt. Δ luôn là trần trừ chạy đủ và điểm thấp hơn tốt hơn. [Manifest](../../experiments/energy/v6-preflush-duration/manifest.json) · [Bảng cặp](../../experiments/energy/v6-preflush-duration/pairs.csv).

| Tòa | Ca | Điểm chạy đủ | Điểm áp trần | Tổng Δ điểm | Δ điểm/buổi | Δ phạt tiện nghi/bước có người |
|---|---|---:|---:|---:|---:|---:|
| 1 | d05 | 2,426355 | 2,426355 | 0 | 0 | 0 |
| 4 | d03 | 4,709615 | 4,709615 | 0 | 0 | 0 |
| 7 | d02, d04 | 4,128415 | 4,129628 | +0,001213 | +0,000606 | +3,03 × 10⁻⁷ |
| 8 | d01 | 1,464650 | 1,469300 | +0,004650 | +0,004650 | −7,38 × 10⁻⁷ |
| **Tổng / trung bình toàn mẫu** | **5 buổi** | **12,729035** | **12,734898** | **+0,005863** | **+0,001173** | **−2,02 × 10⁻⁸** |

Cả ba ca đổi lệnh đều có Δ dương (d01 +0,004650, d02 +0,000723, d04 +0,000490) và nằm trong biên gần hòa ±0,005. Trên 1.090 bước có người, phạt tiện nghi trung bình là 2,34974 × 10⁻⁵ khi chạy đủ và 2,34772 × 10⁻⁵ khi áp trần. Riêng d04 tăng **7,45 × 10⁻⁷** điểm phạt/bước có người, vượt ngưỡng cho phép **1 × 10⁻⁷**. Tổng độ lệch nhiệt có trọng số số người tăng 0,000145 K·người·giờ.

Ở cùng hạn 19:00 ngày sau cho cả năm cặp, tổng điểm chạy đủ là 18,277802 và áp trần là 18,284004, chênh **+0,006202 (+0,0339%)**. Trần lợi ích khi chọn nhánh có điểm thấp nhất từng buổi trên train bằng 0, kể cả khi áp dụng ràng buộc tiện nghi.

## Độ bất định theo tòa

Lấy Δ điểm trung bình trong từng tòa, sau đó cho mỗi tòa trọng số bằng nhau. Bootstrap theo cụm liệt kê toàn bộ 4⁴ = 256 cách lấy bốn tòa có hoàn lại. Hai ca Phoenix thuộc cùng một cụm. Khoảng phần vị 95% là mô tả độ bất định của mẫu bốn tòa.

| Đại lượng | Ước lượng cân bằng theo tòa | Khoảng bootstrap 95% |
|---|---:|---:|
| Δ điểm mỗi buổi, cửa sổ chính | +0,001314 | [0,000000; +0,003487] |
| Δ điểm mỗi buổi, tại hạn chung | +0,001362 | [0,000000; +0,003523] |
| Δ phạt tiện nghi mỗi bước có người, cửa sổ chính | −1,09 × 10⁻⁷ | [−5,54 × 10⁻⁷; +2,27 × 10⁻⁷] |

Bỏ lần lượt một tòa, ước lượng Δ điểm của cửa sổ chính nằm trong [+0,000202; +0,001752]. Ước lượng thấp nhất xuất hiện khi bỏ tòa 8. Mẫu nhỏ gồm các buổi được chọn trước theo thời tiết với một seed. Quyết định dừng dựa trên điểm và chốt tiện nghi quan sát được ở train.

## Điện quạt và chi phí hồi phục

| Tòa | Δ điện quạt cả cửa sổ (kWh) | Δ điện lạnh cả cửa sổ (kWh) | Δ điện quạt đoạn hồi phục (kWh) | Δ điện lạnh đoạn hồi phục (kWh) | Δ điểm đoạn hồi phục |
|---|---:|---:|---:|---:|---:|
| 1 | 0 | 0 | 0 | 0 | 0 |
| 4 | 0 | 0 | 0 | 0 | 0 |
| 7 | −0,355212 | +0,497305 | +0,001850 | +0,000036 | +0,00001257 |
| 8 | −1,051914 | +1,527033 | +0,000303 | 0 | +0,00000270 |
| **Tổng** | **−1,407126** | **+2,024339** | **+0,002153** | **+0,000036** | **+0,00001527** |

Phần tiết kiệm điểm trước 06:00 là 0,012221. Trong ca làm việc, điểm tăng 0,018069 và điện lạnh tăng 2,018013 kWh. Toàn cửa sổ ghi nhận tổng điện tăng 0,617213 kWh, carbon tăng 0,071116 kg, chênh gas và điện bơm bằng 0. Đoạn hồi phục bắt đầu từ 19:00 của ngày thử.

## Tái lập

```powershell
python -X utf8 -m research.energy.evaluate_v6_preflush_rule --output experiments/energy/v6-preflush-rule/results.json
```

Script kiểm SHA-256 của bộ bàn giao Chat 1 rồi chấm điểm từ các cặp train. Chat 2 đóng hướng dùng trần cố định và chưa mở Chat 3 vì tập train có 0 ca cải thiện và 0 lợi ích chọn nhánh. Có 0 lượt nộp Kaggle.
