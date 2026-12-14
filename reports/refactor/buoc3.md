# Bước 3 · Kiểm tra sổ kết quả ngày 14/12/2026

Thực hiện trên `refactor/hop-nhat`, bắt đầu từ `497ab4b`. Sau khi fetch, `origin/main` vẫn là `8d7e4fa`. Commit `b792ecc` hợp nhất dữ liệu và cách sinh tài liệu. Commit `7b7be06` thêm kiểm thử.

## Đọc sổ

- [Sổ JSON](../../hvac/versions.json) có 27 policy nạp được và 29 mục theo dõi qua notebook hoặc tư liệu lịch sử. Có 24 mục COMPLETE, 1 mục kế thừa, 5 mục PENDING và 26 mục nghiên cứu, ứng viên, chưa nộp hoặc không có điểm. Đây là số mục, không phải số lượt nộp. Hai ID của v3 cùng mô tả một notebook CMA, phiên bản 1.
- [README](../../README.md) tóm tắt bản chính. [VERSIONS](../../docs/VERSIONS.md) phân biệt train, dev, K2, hồi phục và điểm công khai. [FLOW](../../docs/FLOW.md) có 40 nút. [Nguồn sơ đồ](../../docs/experiments/flow.json) giữ quan hệ và kết luận. Mọi điểm Kaggle hiển thị trong FLOW tra theo mã từ sổ.
- [Danh mục](../../kaggle_submission/README.md) đối chiếu đủ 46 notebook trong kaggle_submission và một gói CPU v6 + T11. Hai notebook lưu tại W01 được dẫn theo băm trong [bảng gốc đợt 2](dot2_sha256.json). Giữ nguyên notebook, policy, báo cáo track và kế hoạch kiểm kê. Không nhập lại ba bản đã gỡ. Tệp có tên cũ của S23b thuộc dòng dò từ S22.
- [Biên nhận Kaggle](../../docs/experiments/kaggle-results.md) giữ hai bảng ngày 10 và 12/12. Với bản có điểm nhưng thiếu ID, sổ để trống ID. Không gán bài chỉ vì trùng điểm. Không dùng số giả trong log. Công cụ cập nhật A và D1 nhận đúng mã bài, kiểm tra dữ liệu rồi sinh bảng từ sổ. Điểm mới không tự thay bản chính.

## Bằng chứng và phạm vi

**Bản chính vẫn là v23c + T11 1,5 K, bài 59840485.** Chủ dự án đã xác nhận bằng ảnh Kaggle. **0.00934** là điểm tốt nhất trong các bản dùng hằng số do nhóm dò. Các bài thử với hằng số bên ngoài không nằm trong sổ này. Không có xác nhận mới cho bốn bài sau.

| Bản | Mã bài | Kaggle | Bằng chứng |
|---|---:|---|---|
| v23d H2 | 59853340 | PENDING | [Đợt 1](dot1.md) ghi tệp nộp chưa xác định |
| A | 59854779 | PENDING | [Biên nhận dev_14](../v23c/kaggle.csv) |
| D1 | 59847507 | PENDING | [Biên nhận dev_14](../v23c/kaggle.csv) |
| Early15 | 59849789 | PENDING | [T14.1](../t14/README.md), tách khỏi T14.2 |

- [T6](../tracks/t6.json) chấm g01-02 có trọng số. [Vòng A–H](../v23c/t6/xep_hang.csv) dùng v23c làm mốc riêng. [Dev_14](../v23c/dev14/ket_qua.csv) có 14 cặp trong 30 ngày. Các mức thay đổi luôn gắn với đối chứng trong cùng phép đo.
- [K2](../tracks/t10_k2p2t11.json) ghi v23d + T11 đạt 0.01021239 trên 11 ca, 7 ngày mỗi ca. Giảm 1,184% so với v6, giảm 0,203% so với H2, đạt 5/5 tiêu chí. Bản này chưa có ID và chưa có điểm Kaggle. PENDING không xác nhận đã nộp. [Hồi phục 10 ngày](../tracks/t11_recovery.md) chỉ đo mức nới trên nền v6.
- [T13-N2](../tracks/t13_submission.json) có đầy đủ ID, SHA-256 và điểm. Các điểm S22, S23b và S24 theo bảng công khai ở `origin/track/v21-v24-tung-ban@1223259`. Không dùng tỷ lệ giảm trên mô phỏng để suy ra điểm Kaggle.

## Kiểm chứng ngoại tuyến

| Phạm vi | Đạt | Lỗi | Loại trước vì cần simulator |
|---|---:|---:|---:|
| tests/ | 175 | 1 | 8 |
| Nghiên cứu v23c, các lớp bổ sung và phân tích lượt chạy | 121 | 0 | 0 |
| Controllers, iteration2, model, RL | 147 | 0 | 0 |
| Tổ hợp dev14 | 3 | 0 | 0 |
| ML HBD | 8 | 0 | 38 |
| Occupancy, phát lại quỹ đạo | 0 | 0 | 6 |
| **Tổng** | **454** | **1** | **52** |

Dùng cùng cách cô lập dữ liệu và tiến trình như [đợt 2](dot2.md). Đọc dữ liệu từ W01 và ZIP đầu vào T10 từ W07. Không thử dừng tiến trình thật. Lỗi duy nhất vẫn ở [test_inspect_data.py](../../tests/eda/test_inspect_data.py) dòng 92 do `building_0500/minneapolis_1` có trên đĩa ngoài danh sách huấn luyện. Không sửa điều kiện kiểm thử hoặc starter-kit.

[12 kiểm thử mới](../../tests/hvac/test_version_ledger.py) đều đạt, gồm kiểm tra biên nhận, nguồn tập chấm, SHA-256, nhập điểm giả trong bộ nhớ và phát hiện bảng lệch. Sinh lại 18 đầu ra không đổi byte. Các lệnh sau kiểm tra đồng bộ ngoại tuyến.

~~~powershell
python -X utf8 -B -m tools.update_versions --check
python -X utf8 -B tools/build_flow.py --check
python -X utf8 -B -m pytest -q tests/hvac/test_version_ledger.py
~~~

[Kiểm thử lệnh](../../tests/hvac/test_v23_parity.py) khớp 2.016/2.016 bước và sau reset cho v6, v23c, H2 và ba bản T11 tương ứng. Cả hai cách đóng gói H2 khớp. SHA-256 chuỗi lệnh trùng mốc đợt 2. Kiểm tra cả sáu trường hợp kích hoạt T11 riêng, v12, v15d, v21 nhánh C, H2 lắp từ khóa K2 và [T13-N2](../../tests/hvac/test_t13_submission.py).

Không đo lại điểm mô phỏng, không chạy máy chủ Kaggle, không truy vấn tài khoản hay nộp bài. Không push, không merge, không viết lại lịch sử. Giấy phép notebook của une-vie-à-viber **CHƯA XÁC MINH**. Không công khai kho trước khi làm rõ.
