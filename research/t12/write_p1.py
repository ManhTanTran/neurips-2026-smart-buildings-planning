"""Xuất báo cáo tiếng Việt sau khi chạy analyse_p1.py."""
from analyse_p1 import OUT, DATA, PARTS, ARMS
import pandas as pd

def read(name):
    return pd.read_csv(OUT/f"{name}.csv")

def fmt(v):
    return f"{v:.2f}".replace(".",",")

def line(*values):
    return "| "+" | ".join(str(v) for v in values)+" |\n"

names={"v23c":"v23c","a":"a","p1":"P1"}
scores=read("diem")
weekly=scores.query("start==0 and end==24")
effects=read("hieu")
summary=read("hoi_nhiet")
rooms=read("phong")
roomdiff=read("hieu_phong")
report="""# T12 · P1 trên Minneapolis 1015

**P1 chưa cải thiện điểm gộp.** Điểm tuần trung bình của P1 là 0,037489835, cao hơn v23c 0,0342% và cao hơn nhóm a 0,0647%. So với v23c, phạt tiện nghi giảm 31,55 µđ nhưng năng lượng và carbon tăng 44,36 µđ. So với a, P1 tiết kiệm 289,01 µđ năng lượng và carbon nhưng chịu thêm 313,24 µđ phạt. Hai seed có cùng thời tiết và không đại diện cho các tòa khác.

[Kaggle CPU riêng tư, phiên bản 1](https://www.kaggle.com/code/tantranmanh/t12-p1-cpu/versions/1) đã hoàn tất ngày 14/12/2026. Cả sáu lượt thử 4 bước đều đạt trước khi chấm 7 ngày. Kiểm tra 12.096 bước, 520.128 dòng phòng, quan sát đầu và SHA-256 số người theo phòng. Hai đối chứng khớp lệnh và các thành phần điểm của ABCD. Mỗi seed dùng chung lịch người cho cả ba nhánh.

[Quy tắc P1](../P1.md) giữ các hằng số v23c, cộng 1–2 bước dự phòng tùy lịch sử lạnh từng phòng trong chính kịch bản. Nhóm a trả riêng LEAD_BASE_HOURS và LEAD_HOURS_PER_K về v6. Không điều chỉnh ngưỡng sau khi chấm.

## Điểm tuần

Đơn vị µđ bằng một phần triệu điểm tuần. Mỗi thành phần đã nhân trọng số. Điểm thấp hơn tốt hơn. Hiệu bằng đối chứng trừ P1, số dương nghĩa là P1 giảm chi phí.

| Seed | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |
|---|---|---:|---:|---:|---:|
"""
for _,row in weekly.iterrows():
    report+=line(row.seed,names[row.arm],*[fmt(row[k]) for k in PARTS])
for arm in ARMS:
    report+=line("TB",names[arm],*[fmt(v) for v in weekly[weekly.arm==arm][PARTS].mean()])

report+="""
- **73001.** P1 kém v23c 38,69 µđ và kém a 30,91 µđ. So với v23c, tiết kiệm 69,50 µđ trước 04 giờ không đủ bù 92,30 µđ tăng trong 04–06. Phạt 06–10 giảm 16,73 µđ, chi phí năng lượng và carbon cùng khung tăng 23,81 µđ.
- **73002.** P1 tốt hơn v23c 13,06 µđ nhưng kém a 17,55 µđ. So với v23c, 00–06 tiết kiệm 103,78 µđ. Khung 09–19 tăng tổng chi phí 84,14 µđ. Phạt 06–10 giảm 52,50 µđ, năng lượng và carbon cùng khung tăng 53,76 µđ.
- Cả hai seed đều có tổng chi phí 06–10 cao hơn v23c dù giảm phạt. P1 chỉ có lợi về tổng điểm ở seed 73002 sau khi tính các giờ khác.

## Chênh lệch từng khung

Lấy giờ đo reward, sau lệnh 5 phút. Mỗi ô là tổng trong khung chia cho toàn bộ 2.016 bước rồi nhân một triệu. Các khung bắt đầu lúc 06 giờ lồng nhau, không cộng lặp. Để khớp tổng tuần, dùng 00–04, 04–06, 06–09, 09–19 và 19–24.
"""
for seed in (73001,73002):
    report+=f"\n### Seed {seed} · đối chứng trừ P1 (µđ)\n\n| Đối chứng | Giờ | Tổng | Tiện nghi | Năng lượng | Carbon |\n|---|---|---:|---:|---:|---:|\n"
    for row in effects[effects.seed==seed].itertuples():
        label="Cả tuần" if row.start==0 and row.end==24 else f"{row.start:02d}–{int(row.end):02d}"+(":30" if row.end==6.5 else "")
        report+=line(row.reference,label,*[fmt(getattr(row,k)) for k in PARTS])

report+="""
## Hồi nhiệt 06–10

Bốn ngày có người 21–24/02/2023. Mỗi seed có 172 lượt phòng–buổi mỗi nhánh. Theo P0, tính từ 06:00 đến mẫu đầu của ba lần đo liên tiếp đạt ngưỡng 294 K trước 10:00. Gán 240 phút cho lượt chưa đạt, nên thời gian chờ trung bình có giới hạn. Tái lạnh là từng đạt rồi xuống dưới ngưỡng trong cùng buổi. Tính cả phòng trống khi đo nhiệt, chỉ tính người đang có mặt khi chấm phạt.

| Seed | Nhánh | Chờ TB (phút) | Lạnh lúc 06:00 | Chưa đạt | Tái lạnh | Lạnh và van mở hết (mẫu) | Phạt 06–10 (µđ) |
|---|---|---:|---:|---:|---:|---:|---:|
"""
for row in summary.itertuples():
    report+=line(row.seed,names[row.arm],fmt(row.delay),row.late,row.miss,row.relapse,row.full_cold,fmt(row.penalty))

report+="""
**Điểm đáng chú ý**

- P1 giảm số lượt chưa đạt từ 28 xuống 26 nhờ phòng 17 ngày 24/02. P1 đạt lúc 09:45 và 09:40 theo hai seed, còn cả hai đối chứng chưa đạt trước 10:00. Dù vậy, số lượt tái lạnh tăng từ 27 ở v23c lên 32 ở P1. Thời gian chờ trung bình là 35,12 phút ở P1, 34,88 ở v23c và 31,66 ở a.
- Phòng 27 vẫn dưới ngưỡng suốt 06–10 trong cả tám buổi ở cả ba nhánh. Phòng 40 chậm hơn v23c 16,25 và 20 phút. Phòng 30 giảm phạt 16,54 và 25,72 µđ, nhưng đạt ngưỡng muộn hơn 8,75 phút ở 73001 và sớm hơn 10 phút ở 73002. Thời điểm người có mặt ảnh hưởng tới phạt nên thời gian hồi nhiệt và phạt có thể thay đổi khác hướng.
- Mỗi seed có 9 bước cho phép khởi động sớm trên toàn tòa, không phòng nào vượt 2 bước sớm trong một buổi. Tổng 2.184 lượt phòng thay đổi mục tiêu trong hai seed, gồm 202 lượt dùng mức 1 và 1.982 lượt dùng mức 2. Đây là số lần điều chỉnh mục tiêu trong toàn giai đoạn hồi nhiệt, khác số bước khởi động sớm. Các phòng chung thiết bị có thể chịu ảnh hưởng gián tiếp.
- Trong 06–10, van mở ít nhất 99,99% khi còn lạnh ở 1.628 mẫu P1, 1.624 mẫu v23c và 1.487 mẫu a. Không thể kết luận hệ thống thiếu công suất chỉ từ độ mở van.

## Chi tiết cả 43 phòng

Các cột chờ là phút trung bình của bốn buổi, phạt là µđ đóng góp vào điểm tuần trong 06–10. Cột cuối đếm số buổi P1 chưa đạt trên bốn buổi.
"""
for seed in (73001,73002):
    report+=f"\n### Seed {seed}\n\n"
    for ref in ("v23c","a"):
        d=roomdiff[(roomdiff.seed==seed)&(roomdiff.reference==ref)].delay
        report+=f"So với {ref}, P1 nhanh hơn ở {(d>0).sum()} phòng, chậm hơn ở {(d<0).sum()} phòng và bằng ở {(d==0).sum()} phòng. "
    report+="\n\n| Phòng | Chờ v23c | Chờ a | Chờ P1 | Phạt v23c | Phạt a | Phạt P1 | Chưa đạt P1 |\n|---:|---:|---:|---:|---:|---:|---:|---:|\n"
    for i,g in rooms[rooms.seed==seed].groupby("id"):
        g=g.set_index("arm").loc[ARMS]
        report+=line(i,*map(fmt,g.delay),*map(fmt,g.penalty),g.loc["p1","miss"])
report+="""
## Dữ liệu và phạm vi

[Điểm tuyệt đối](diem.csv) · [Hiệu theo khung](hieu.csv) · [43 phòng theo seed](phong.csv) · [Hiệu từng phòng](hieu_phong.csv) · [Từng phòng và buổi](buoi.csv) · [Từng ngày](ngay.csv) · [Mã phân tích](../analyse_p1.py).

Cột delay là thời gian chờ giới hạn, miss là số buổi chưa đạt, relapse là số buổi tái lạnh, penalty là phạt 06–10 tính bằng µđ. deficit là độ thiếu nhiệt tích lũy trung bình mỗi buổi tính bằng K·phút. Cột one, two và early đếm lượt thay đổi mục tiêu mức 1, mức 2 và lượt sớm trong toàn tuần. Tệp gốc ở experiments/T12-P1/results.

P1 chưa cho thấy lợi ích tổng điểm ổn định trên tập phát triển này. Chưa chạy tập xác nhận, chưa triển khai Bước 2.
"""
(OUT/"README.md").write_text(report,encoding="utf-8")

