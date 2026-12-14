# ML HBD · Nghiên cứu lịch sử pha 0–7

Nguồn origin/feat/ml-hbd-phase0-7 tại b2598ab. Dự án con giữ các đường dẫn tương đối của mô hình, ba notebook, bảng số liệu và [giấy phép HBD của nmindui](research/baselines/LICENSE_HBD_APACHE2.txt). [Báo cáo cuối](reports/final_capstone_report.md) và [kế hoạch](docs/ml_hbd_plan.md) mô tả thí nghiệm gốc. Không cộng điểm của dòng này vào T5.

Chạy trong thư mục research/ml_hbd với tiến trình Python riêng để tên gói research và tests không trùng dự án chính. Các lệnh dựng notebook ghi bản mới dưới experiments/notebooks. Thư mục starter-kit vẫn thuộc gốc kho. Các bài rollout, đo độ trễ và đối chiếu tòa thật cần môi trường mô phỏng.

Kiểm thử ngoại tuyến với Python 3.12, NumPy, SciPy, scikit-learn và pytest

~~~sh
python -X utf8 -B -m pytest tests -k "synthetic or missing_zone_map_graceful_fallback or shortfall_equiv or sobolev or bellman or trained_r0 or notebook_structure"
~~~

Giữ riêng các bản [RLS](kaggle_submission/hbd-rls-v1.ipynb), [điều phối](kaggle_submission/hbd-aligned-v2.ipynb) và [giá trị](kaggle_submission/hbd-value-v3.ipynb). Không đưa dữ liệu thô, phiên mô phỏng hoặc các phần phụ thuộc ngoài Git vào đây.

## Nạp công cụ dựng fold v6

[Công cụ dựng fold](../energy/rebuild_v6_geometry_fold.py) dùng ba mô-đun của dự án con này. Từ thư mục research/ml_hbd, có thể kiểm tra import mà không chạy hàm main hay khởi tạo môi trường.

~~~sh
python -X utf8 -B -c "import runpy; runpy.run_path('../energy/rebuild_v6_geometry_fold.py', run_name='kiem_tra')"
~~~
