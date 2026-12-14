# T15 · Thử nghiệm hồi phục, Giai đoạn 1

[Đọc báo cáo và các bảng kết quả](../reports/tracks/t15.md). Trên 8 ca, M1 tăng điểm 2,687% và M3 tăng 1,060% so với v23a. O giảm 1,071% so với T. Chỉ M2 đạt ngưỡng xin duyệt Giai đoạn 2. O cần nhãn tương lai, tuyệt đối không dùng để nộp.

## Ý tưởng và mã

Ba ý tưởng từ mô tả [adaptive MPC v4](https://github.com/Duonglt1812/smart-building-competition/tree/aaec515) được thử trên HBD. [policy.py](policy.py) tính giờ làm mát theo năng lực (M1), so các chuỗi lệnh 30 phút (M3) và ghép T11 1,5 K (T). [trial.py](trial.py) đo trần của việc nhận biết phòng trống (M2) bằng nhánh O. [run.py](run.py) điều phối các tiến trình và giữ trạng thái tại mốc kiểm tra. Mã HBD và giấy phép nằm trong [v23a](../kaggle_submission/v23a_regime_full.ipynb) và [T11](references/t11_v23a_1p5k.ipynb).

## Kiểm tra ngoại tuyến

Từ thư mục t15, dùng Python 3.11 với NumPy và pandas. Hai lệnh dưới đây không khởi chạy simulator.

```sh
python test_offline.py
python report.py
```

Lệnh thứ hai tái tạo 9 CSV trong reports/tracks. Đọc [bảng theo ca](../reports/tracks/t15_theo_ca.csv) trước, rồi đối chiếu [từng giờ](../reports/tracks/t15_theo_gio.csv), [các khung giờ](../reports/tracks/t15_khung_gio.csv) và [kết quả bỏ từng ca](../reports/tracks/t15_bo_tung_ca.csv). Mỗi chỉ số delta là nhánh thử trừ đối chứng. Điểm thấp hơn tốt hơn.

- results/smoke chứa biên nhận 4 bước của 8 ca.
- results/recovery chứa 32 NPZ gốc và 8 biên nhận kích hoạt. Mỗi dòng counters lần lượt ghi đổi lệnh, đủ điều kiện, phòng trống, nhận đúng và nhận nhầm. Ba cột cuối dùng cửa sổ chẩn đoán chung với B0. Mỗi dòng errors của M1 ghi bước dự báo, bước mở cửa, chỉ số phòng, cờ không kịp, nhiệt độ dự báo và thực đo theo K.
- references chứa checkpoint v23a và v6 từ T11 cùng các trường đối chứng T12 cần cho báo cáo. Nhóm a chỉ có ở 1015 và 1028.
- sha256.json khóa dữ liệu, notebook và cấu hình đã dùng.

## Notebook Kaggle

[kaggle/smoke](kaggle/smoke) và [kaggle/recovery](kaggle/recovery) giữ nguyên gói thử và gói đo riêng tư đã chạy trên Kaggle CPU. Cả hai chỉ phục vụ thí nghiệm. Không cần chạy lại để xem kết quả.

Nếu cần đóng gói lại từ mã nguồn, đặt biến môi trường T15_T11_BOOK trỏ đến tệp gốc T11-occupancy-recovery/v23a/t11_recovery_v23a.ipynb. Chạy `python build.py smoke` hoặc `python build.py recovery` để tạo gói trong tmp. Bước này chỉ đọc dữ liệu T11 và kiểm tra SHA-256, không gửi notebook lên Kaggle.
