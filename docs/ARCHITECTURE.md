# Kiến trúc HVAC từ Heat-Balance Dispatch

`hvac/registry.py` tra lớp điều khiển từ mã ngắn. `hvac/versions.json` lưu thư mục, phiên bản cha, kết quả và xuất xứ. Mỗi lượt mô phỏng tạo một policy từ metadata của tòa đang chạy. Luồng điều khiển dùng quan sát hiện tại và bộ nhớ trong lượt đó.

Cấu trúc thư mục theo phiên bản, notebook sinh tự động và cách trình bày ablation tham khảo repo ML. [README mẫu](https://github.com/manhtranVN/ML/blob/main/README.md) · [Kiến trúc mẫu](https://github.com/manhtranVN/ML/blob/main/docs/ARCHITECTURE.md)

| Phiên bản | Module và trách nhiệm |
| --- | --- |
| `v0_baseline` | `policy.py` là HBD nguyên bản. `SOURCE.md` và `LICENSE` ghi nguồn. |
| `v1_modular` | `constants.py` gom tham số. `observer.py` mô hình nhiệt từng phòng và bù một bước trễ. `occupancy.py` phát hiện phòng trống. `schedule.py` đặt dải nhiệt và khởi động buổi sáng. `dispatch.py` chọn điểm vận hành từng AHU. `hot_water.py` đặt van sưởi, bơm và nước nóng. `policy.py` điều phối và lưu lệnh đã chọn vào bộ quan sát. |
| `v2_hot_guard` | Kế thừa v1. Thử lại lưới áp suất cao hơn khi phòng nóng kéo dài, damper bão hòa, cấp gió ở mức nhiệt thấp nhất và gió ngoài đủ nóng. Chỉ dùng phương án mới nếu công suất làm mát tăng ở mọi phòng kích hoạt chốt. |
| `v3_cma` | Kế thừa v2 và thay đúng 15 tham số g04-06. |
| `v4_last_step` | Kế thừa v3. Dùng giờ trong quan sát, `comfort_mode_now` và `evening_start_hour` để nhận bước cuối ca. Tắt AHU, đóng van và về mức nước nóng chờ của v3 khi nhiệt độ thả trôi dự báo đạt sàn 273,15 K. |
| `v5_tank_drain` | Kế thừa v4. Trong `DRAIN_HOURS = 1.0` trước khi hết ca, hạ điểm đặt nước nóng về 310 K nếu mọi van sưởi dưới 95% độ mở. Lệnh bơm và van dùng phương án của cha. |

`hvac/common` giải mã giờ và thứ, đổi giá trị cảm biến về Kelvin và mã hóa lệnh. v1 triển khai lại các phương thức của v0 trong các module trên. Từ v2 trở đi, mỗi lớp con kế thừa lớp điều khiển trước. Cờ `comfort_mode_soon` trong simulator nhìn trước 60 phút. Nhận biết bước 5 phút cuối dựa vào giờ quan sát và kết thúc ca từ metadata.

## Các bản ghép từ track

T8 dùng lớp v21 với tham số của nhánh C. T9 và T13 dùng chung khung v22. T10 dùng v24 để theo dõi nhiệt độ ngoài trời và đổi bộ. v24 kế thừa v6, còn H2 (v23d) gắn hai bộ tham số đã khóa vào v24. Bộ ấm lấy từ v23c, bộ lạnh lấy từ T10. Khi thiếu giá trị hợp lệ tại một cảm biến ngoài trời đã ánh xạ, H2 giữ nguyên trung bình và bộ hiện tại.

T11 1,5 K dùng chung một lớp bọc cho v6, v23c và v23d. Bản nghiên cứu 0,5 K giữ riêng để khớp biên nhận cũ. [Sổ phiên bản](VERSIONS.md) ghi từng mã, khóa notebook và nguồn điểm.

## Luồng một bước

```mermaid
flowchart LR
    A["Quan sát và metadata"] --> B["Giải mã thời gian, nhiệt độ"]
    B --> C["Cập nhật bộ quan sát và nhận biết phòng trống"]
    C --> D["Dự báo nhiệt độ và chọn dải mục tiêu"]
    D --> E["Chọn điểm vận hành AHU và công suất coil"]
    E --> F["Chọn áp suất bơm, van và điểm đặt nước nóng"]
    F --> G["Mã hóa lệnh liên tục và rời rạc"]
    F --> H["Lưu công suất đã chọn cho bước sau"]
    H -.-> C
```

Các thay đổi cuối ca đi qua cùng đường cập nhật bộ quan sát. Khi AHU tắt, bộ quan sát ghi lưu lượng và nhiệt coil đã chọn bằng 0. Hạ điểm đặt nước nóng tác động qua nhiệt độ nước đo được ở các bước sau.

## Tái lập

Chạy từ gốc repo với Python của môi trường R2.

```powershell
..\.venv-r2\Scripts\python.exe -X utf8 -B -m pytest -q tests/hvac
..\.venv-r2\Scripts\python.exe -X utf8 -B -m tools.build_notebook v0 v1 v2 v3 v4 v5
..\.venv-r2\Scripts\python.exe -X utf8 -B -m tools.run_version v3 --suite screen --baseline-only
..\.venv-r2\Scripts\python.exe -X utf8 -B -m tools.run_version v4 --suite screen
..\.venv-r2\Scripts\python.exe -X utf8 -B -m tools.run_version v5 --suite screen
..\.venv-r2\Scripts\python.exe -X utf8 -B -m tools.run_version v3 --suite dev --check-archive --workers 1
..\.venv-r2\Scripts\python.exe -X utf8 -B -m tools.run_version v4 --suite dev
..\.venv-r2\Scripts\python.exe -X utf8 -B -m tools.run_version v5 --suite dev
..\.venv-r2\Scripts\python.exe -X utf8 -B -m tools.update_versions
```

Kiểm tra khớp lệnh và chấm theo cặp cần starter kit cùng bộ dữ liệu nghiên cứu cục bộ. Dữ liệu P2, kịch bản dev đã sinh, trace và snapshot CMA-ES nằm trong `experiments/`. Sáu notebook trong `kaggle_submission/` đã nhúng toàn bộ mã điều khiển.

Kiểm tra khớp lệnh và chấm mô phỏng cần ba đầu vào cục bộ ngoài Git. Dùng starter kit tại commit đã ghim, bộ dữ liệu nghiệm chứng trong `experiments/` và bản tham chiếu Hot Loop có SHA-256 được khóa trong `research/occupancy/base_policy.py`. Hai notebook Hybrid P5 lưu tại máy được ghi riêng trong manifest phát hành. Các notebook HBD đã đóng gói dùng trực tiếp trên Kaggle sau khi gắn dữ liệu cuộc thi.

Công cụ đóng gói xếp các file Python theo phụ thuộc, nhúng vào từng ô cùng giấy phép Apache-2.0 và so lệnh đã qua `action_spec` trước khi ghi notebook. Bộ kiểm tra khớp lệnh v1–v3 dùng hai tòa P2. Kiểm tra notebook dùng tòa 43 phòng từng dùng với HBD gốc.

Bộ chấm kiểm tra RAM trước khi cấp tiến trình. Trace mới ở `experiments/hvac/study/<suite>/<id>/`. Fingerprint gồm file mô phỏng, dữ liệu kịch bản, module chung và các file Python trong chuỗi kế thừa. `results_from` được dùng khi kiểm tra khớp lệnh đã qua và checksum mã nguồn còn khớp. Kết quả dev của v3 lưu điểm thành phần và checksum mỗi lượt. So sánh ghép cặp với v3 có đủ điểm, bootstrap và điều kiện qua. Bảng theo giờ cần chuỗi điểm từng bước.

## Bài học ablation

- Chốt áp suất v2 giảm điểm dev 0,185% so với v1 qua 14 cặp. Bootstrap 95% từ −0,482% đến −0,018%. [Báo cáo Phoenix](../reports/energy/phoenix-guard-dev.md)
- Bộ g04-06 giảm 1,594% qua 14 cặp so với v2. Cả sáu khí hậu cải thiện điểm trung bình, chủ yếu nhờ giảm phạt tiện nghi. [Báo cáo CMA-ES](../reports/energy/cma_hbd.md)
- Khởi động muộn làm tăng điểm ở hai ca HBD thử nhanh. Làm mát ban đêm chưa kích hoạt trong hai ca thử. P6 và E4 đều có điểm công khai cao hơn HBD dù có ca thử nhanh khả quan. [Các thử nghiệm đã loại](VERSIONS.md#đã-thử-và-loại)
- Trên 5 cặp sàng lọc, v4 giảm 0,214% so với v3. v5 thay đổi lệnh nước nóng ở cả 5 ca nhưng điểm từng ca vẫn khớp v4. Quyết định cho hai bản dựa vào 14 cặp phát triển. [Báo cáo v4](../reports/versions/v4.md) · [Báo cáo v5](../reports/versions/v5.md)

## Các track và mã dùng chung

- [Chỉ mục T1–T15](../reports/tracks/README.md) nối từng báo cáo với thí nghiệm. Khai báo lớp và quan hệ kế thừa trong [sổ dữ liệu](../hvac/versions.json). Tên S21–S24 là các notebook dò mô phỏng, không phải lớp HVAC.
- T8, T9, T11 tính trước và T13 dùng [checkpoint chung](../research/checkpoints.py). T11 chỉ ghi JSON nén. Các track còn lại giữ JSON và NPZ ở định dạng gốc, loại tệp tạm và kiểm SHA khi phục hồi. T13 dùng trực tiếp policy lập kế hoạch của T9.
- [Công cụ đóng gói](../tools/build_notebook.py) giữ riêng cách ghép mô-đun T1, lớp kế thừa T2 và thành phần T5. Cả ba chèn mã trước ô máy chủ, giữ ô giấy phép. [Tạo v23c](../tools/build_v23c.py) lấy tám hằng số từ chính lớp Python.
- [T11 tính trước](../research/t11_lookahead/) và [T11 phòng trống](../research/t11_occupancy/) là hai hướng độc lập. Lớp thử nghiệm 0,5 K giữ mã đã khóa cùng notebook. Bản 1,5 K của v6 dùng cửa sổ hồi phục riêng. v23c và H2 dùng lịch theo thứ.
- [ML HBD](../research/ml_hbd/) có mã, test và mô hình lịch sử riêng để bảo toàn đường dẫn gốc. T5 tách các thành phần cần so sánh trên nền v6.
- [Lịch sử các pha](PHASE_HISTORY.md) và [kho tài liệu cũ](archive/README.md) lưu các quyết định trước đây. Nội dung lưu trữ không thay thế hướng dẫn chạy hiện tại.
