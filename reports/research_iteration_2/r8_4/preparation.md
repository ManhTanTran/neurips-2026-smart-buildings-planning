# R8.4 — Notebook PID Water đối chứng

Đã đóng gói source `pid.py` và `pid_plus.py` từ starter kit tại commit đã khóa. Notebook mang theo Apache-2.0 LICENSE và NOTICE, không tải hoặc cài gói. Inference adapter chỉ cần metadata và observation chính thức, kiểm shape/finite/bounds và gọi inference server của cuộc thi.

**Kiểm tra ngoại tuyến: PASS, 17.280 action.** Đã compile ba cell code, kiểm source và license nhúng theo SHA-256, và kiểm tham số truyền cho inference server bằng stub cục bộ. Phát lại trọn 8.640 quan sát trên mỗi topology 30 zone/3 AHU và 85 zone/9 AHU từ trace PID Water P6. Tất cả action rời rạc khớp, sai lệch tối đa action liên tục là 0. Không chạy episode simulator mới cho phép kiểm này.

Notebook chưa được gửi Kaggle. Quy trình so sánh sẽ cần phiên bản finalist đã kiểm định và lượt Kaggle do người dùng chạy trong cùng điều kiện. Điểm cục bộ 0.05787 là đối chứng lịch sử trên public, chưa có điểm Kaggle matched.

- Notebook PID Water (ngoài kho, `kaggle_submission/iteration2_pid_water/neurips_2026_smart_buildings_pid_water.ipynb`)
- [Source manifest](../../../kaggle_submission/iteration2_pid_water/pid_water_source_manifest.json)
- [Kết quả kiểm tra](pid_water_notebook_validation.json)
