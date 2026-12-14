"""Xuất báo cáo Bước 1 từ các bảng đã kiểm tra."""
from report_abcd import HERE, new, TESTS_CASES, parts, sha
import pandas as pd
import numpy as np
from zipfile import ZipFile
import json

effects = pd.read_csv(HERE / "hieu_reward_micro.csv")
means = pd.read_csv(HERE / "diem_reward_micro.csv")
ref = HERE.parents[1] / "research/energy/v23c_seeds/run/result/v23c_seeds.zip"
with ZipFile(ref) as z:
    matched = []
    for name in z.namelist():
        if "1015_minneapolis_2" not in name or not name.endswith(".json"):
            continue
        r = json.loads(z.read(name))
        seed = r["seed"]
        if seed not in (73001, 73002):
            continue
        log = name[:-5] + ".csv.gz"
        from hashlib import sha256
        assert sha256(z.read(log)).hexdigest() == r["log_sha"]
        df = pd.read_csv(z.open(log), compression="gzip", float_precision="round_trip")
        with np.load(new / f"building_1015__minneapolis_2_{seed}_v23c.npz") as f:
            for key in ("initial_sha", "occupancy_sha", "action_sha"):
                assert str(f[key]) == r[key]
            for key in parts + ["people", "mean_zone_k", "deviation_people"]:
                np.testing.assert_array_equal(df[key], f[key])
            assert np.max(np.abs(f["comfort"] - .12*f["deviation_people"]/np.maximum(f["people"], 1))) < 1e-8
            assert (pd.to_datetime(df.measured) - pd.to_datetime(df.time) == pd.Timedelta(minutes=5)).all()
        matched.append(seed)
    assert sorted(matched) == [73001, 73002]

report = """# T12 · Chẩn đoán bốn nhóm hằng số trên nền v23c

**Bước 1 đã hoàn tất.** Nhóm a giảm phạt sáng mạnh nhất ở Minneapolis. Nhóm d giảm phạt nhiều nhất tại Singapore, còn nhóm b đứng đầu tại Phoenix. Nếu xét tổng điểm, nhóm a có lợi ở ba trong bốn cặp ca và seed. Không có nhóm nào giảm tổng điểm ở cả bốn.

## Cách đọc

Mỗi lần chỉ trả một nhóm về v6 trên nền v23c. Nhóm a gồm LEAD_BASE_HOURS và LEAD_HOURS_PER_K. Nhóm b gồm BASE_MARGIN, MARGIN_SIGMA và COMFORT_W_PER_K. Nhóm c gồm GAIN_RATE và DISTURBANCE_RATE. Nhóm d chỉ có ELECTRIC_WEIGHT. Các hiệu riêng có thể tương tác, không cộng chúng để giải thích toàn bộ chênh lệch.

**Hiệu = v23c trừ nhánh trong bảng.** Số dương nghĩa là nhánh đó giảm chi phí. Đơn vị µđ bằng 0,000001 điểm trung bình cả ca. Mỗi khoản là tổng thành phần có trọng số trong khung chia cho toàn bộ 2.016 hoặc 2.880 bước, nhân một triệu. Lấy giờ đo reward bằng giờ lệnh cộng 5 phút, gồm mốc đầu và loại mốc cuối. Ba khung chính không bao phủ 19–04. Các khung phụ buổi sáng lồng nhau.

## Kết quả chính

- **1015 / Minneapolis 2.** Trả nhóm a giảm phạt 06–09 lần lượt 209,71 và 265,05 µđ. Riêng 06–08 giảm 170,47 và 211,17 µđ. Đổi lại, năng lượng cộng carbon tăng 586,10 và 561,58 µđ trong 04–06. Sau khi tính cả ngày, chi phí tăng ròng của hai thành phần này còn 328,51 và 338,23 µđ. Tổng điểm xấu đi 7,78 µđ ở seed 73001 và tốt lên 30,61 µđ ở 73002. Chỉ nhóm d cải thiện tổng điểm ở cả hai seed, nhưng mức giảm phạt 06–09 của d nhỏ hơn a.
- **1028 / Singapore 4.** Nhóm d giảm phạt 460,43 µđ, trong đó 379,6 µđ ở 09–19. Nhóm b giảm phạt 435,47 µđ với chi phí bổ sung thấp hơn nên giảm tổng điểm nhiều nhất, 100,34 µđ. Nhóm a chỉ giảm phạt 13,29 µđ.
- **1015 / Phoenix 5.** Nhóm b và d giảm phạt lần lượt 211,99 và 207,11 µđ, nhưng tăng tổng điểm 119,55 và 122,27 µđ. Nhóm a cùng giảm cả ba thành phần, tổng cộng 108,74 µđ. Nhóm c làm phạt tăng 85,56 µđ.
- **Giới hạn.** Phạt cao khi người đến và lợi ích của nhóm a ở Minneapolis phù hợp với giả thuyết cần khởi động sớm hơn. Không xác định được phòng nào lạnh, nóng hoặc thiết bị nào bão hòa từ log này. Không suy rộng tỷ lệ phương sai bốn seed sang hai seed T12. Nếu khảo sát tiếp, nên đo nhiệt độ, setpoint, dự báo và trạng thái van từng phòng trước khi thử tăng dự phòng. Chưa thay đổi policy hoặc triển khai M.

## Kiểm tra thực nghiệm

[Kaggle CPU riêng tư, phiên bản 1](https://www.kaggle.com/code/tantranmanh/t12-abcd-cpu/versions/1) hoàn tất 4 lượt thử nhóm d, mỗi lượt 4 bước, trước 20 lượt dài. Bốn bước thử khớp lệnh, lead_scale, giờ, số người, độ lệch và điểm của lượt dài. Hai seed Minneapolis chạy 6 nhánh × 7 ngày. Singapore và Phoenix chạy 4 nhánh × 10 ngày, dùng lại v6 và v23c. Tải độc lập lần hai cả bốn tệp đối chứng và đối chiếu SHA-256. Kiểm tra quan sát đầu, chuỗi tổng số người và SHA-256 số người theo phòng giữa các nhánh cùng ca, cùng seed.

Hai chuỗi v23c Minneapolis khớp 4.032 bước của phân tích v23c_seeds, gồm SHA-256 quan sát đầu, hành động và số người, từng thành phần điểm, nhiệt độ trung bình và độ lệch theo người. Phạt 06–10 là 1.441,91 và 2.609,14 µđ. Công thức 0,12 nhân độ lệch trung bình theo người, bằng 0 khi trống, sai số dưới 10⁻⁸.

"""
for case, seed in TESTS_CASES:
    report += f"## {case} · seed {seed}\n\n"
    for frame, title, slots in [
        (means, "Giá trị tuyệt đối cả ca", [(0,24,"Cả ca")]),
        (effects, "Chênh lệch so với từng nhánh", [(0,24,"Cả ca"),(4,6,"04–06"),(6,9,"06–09"),(9,19,"09–19")]),
    ]:
        report += f"### {title} (µđ)\n\n| Giờ | Nhánh | Tổng | Tiện nghi | Năng lượng | Carbon |\n|---|---|---:|---:|---:|---:|\n"
        for start, end, label in slots:
            for arm in ("v6","v23c","a","b","c","d"):
                if frame is effects and arm == "v23c":
                    continue
                row = frame[(frame.case==case)&(frame.seed==seed)&(frame.arm==arm)&(frame.start==start)&(frame.end==end)]
                assert len(row) == 1
                values = " | ".join(f"{v:.2f}".replace(".",",") for v in row[parts].iloc[0])
                report += f"| {label} | {arm} | {values} |\n"
        report += "\n"
report += """## Dữ liệu và tái lập

- [Điểm tuyệt đối từng khung theo giờ đo](diem_reward_micro.csv) và [hiệu từng thành phần theo giờ đo](hieu_reward_micro.csv), đơn vị µđ. Có thêm các khung 06–06:30, 06:30–07, 07–08, 06–08, 08–10, 06–10 và 17–19.
- [Điểm trung bình mỗi bước theo giờ lệnh](diem_khung.csv) và [hiệu theo giờ lệnh](hieu_khung.csv) để đối chiếu bảng Kaggle. Cột sum_ là tổng trong khung.
- [SHA-256 và nguồn dữ liệu](kiem_tra_abcd.csv). Các bảng gồm cả 8 ca recovery ban đầu. Tổng 36 lượt dài, 93.312 bước, không tính thử ngắn. Tệp NPZ nằm trong hai thư mục results và abcd-results dưới experiments/T12-step1.
- Chạy report_abcd.py rồi write_abcd.py để kiểm tra và tái lập từ các tệp đã tải cùng bản lưu v23c_seeds. Không khởi động simulator.
"""
(HERE / "bao_cao_abcd.md").write_text(report, encoding="utf-8")
