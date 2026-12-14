# Đợt 2 · Hợp nhất thí nghiệm

Nhánh `refactor/hop-nhat` bắt đầu đợt 2 từ `f66b90d`. Fetch lại toàn bộ đầu nhánh, `origin/main` vẫn ở `8d7e4fa`. [Kế hoạch](../../docs/refactor_plan.md) giữ nguyên kiểm kê ban đầu. [Chỉ mục T1–T15](../tracks/README.md) nối các báo cáo với mã và biên nhận.

## Phạm vi đã nhập

| Nhóm | Nguồn | Quyết định |
|---|---|---|
| T1–T5 | b3616bf, 1523da3, de70e93, ea3f78e, cb2a9e9 | T3 và T4 chỉ có báo cáo. T1, T2 và T5 giữ ba cách ghép policy, dùng chung bước chèn và kiểm tra ô. |
| T6–T9 | 666e739, cf91502, 1b2e8d7, 29050d6, 15e4c62 | Giữ kết luận T6 trên main. Bổ sung khóa Linux và công cụ đóng gói. Giữ T7 ở mức phân tích. T8 khóa nhánh C. T9 cung cấp lớp dùng chung cho T13. |
| T10 | db53c1a | Giữ K1, bộ khung v24, H2, phép đo K2 với T11 và công cụ kiểm tra biên nhận. Dùng điểm đối chứng có sẵn cho tiêu chí K2. |
| T11 | 10416bc và 05769d6 | Tách tính trước khỏi nhận biết phòng trống. Giữ bản 0,5 K cho phép đo cũ. Notebook 1,5 K của đợt 1 không đổi. |
| T12, T14 | W10 tại 17d5506, W01 tại ac339b3 và origin/track/t14 tại 4fd342c | Đổi đường dẫn T12 sang gốc dự án và experiments. Bảng SHA đợt 1 mô tả byte trước khi sửa. Bổ sung ba báo cáo T14 và bảy tệp kết quả từ Git. |
| T13, T15 | dc450bb và 1bc89cd | T13 dùng một bản mã T9. T15 chỉ lấy phần thí nghiệm và báo cáo. Kiểm đủ 16 biên nhận còn giữ theo khóa gốc. |
| ML HBD và dòng dò | b2598ab và 1223259 | Cô lập các pha 0–7, ba notebook, mô hình và giấy phép của nmindui. S21–S24 giữ tên tệp nộp, tách khỏi mã track. |
| Nghiên cứu bổ sung | W01, W23 tại 4ba2330, W25 tại 666e739 | Dùng lại combo_checks.py của main do chỉ khác dòng trống cuối. Đối chiếu D1 bằng mã bài trong CSV, không nhập công cụ theo dõi tài khoản. Giữ bộ kiểm tra heating cùng ba tệp kết quả. |
| Tài liệu | cleanup/repo tại 588319c và W01 | Tách lịch sử, lưu trữ kế hoạch và prompt, đổi đường dẫn tài liệu. Những liên kết đến dữ liệu không phân phối được ghi thành vị trí ngoài Git. Không thay số liệu hoặc kết luận báo cáo cũ. |

## Giới hạn tái lập

- Giấy phép notebook của une-vie-à-viber **CHƯA XÁC MINH**. Không công khai kho khi chưa làm rõ. Ba bản bị gỡ không có trong mã chạy hoặc notebook nhập lại. Các báo cáo lịch sử giữ tên đối chứng. Git vẫn giữ lịch sử cũ.
- Để ở nguồn các trình dựng phụ thuộc mã đã gỡ, khóa T10 chứa trọn bộ tham số đối chứng, notebook hồi phục đối chứng, gói T15 nhúng mã và notebook tham chiếu. Các bảng đo T10 vẫn ghi mốc MILD/COLD lịch sử. Không dùng bộ ấm T10 cho H2.
- T15 cần dữ liệu ngoài Git và lớp nền lịch sử để tái hiện điểm. Bài thử giao diện chạy trên v6 chỉ xác minh cách ghép can thiệp. O dùng nhãn tương lai. Không nhập công cụ cá nhân, trình nộp bài hoặc trình đọc thông tin đăng nhập.
- Không chạy simulator, không nộp Kaggle, không lấy thông tin tài khoản. Không có biên nhận mới xác định tệp của bài H2 59853340. Giữ các worktree còn đầu vào chỉ có ở nguồn.

## Truy vết và phần dùng chung

[Bảng băm](dot2_sha256.json) đối chiếu 602 đường dẫn lấy từ nguồn với blob Git ở `400641e`. Có 461 tệp giữ nguyên byte, gồm cả 32 notebook. 141 tệp còn lại có thay đổi như vị trí import, liên kết, đường dẫn đầu ra hoặc tách mã dùng chung. Các tệp mới viết để kết nối mã và các bảng sinh tự động không thuộc nhóm 602 tệp. Bảng có thêm bốn nguồn gộp vào [checkpoints.py](../../research/checkpoints.py).

- `source_sha256` là băm lúc lấy tệp. `sha256` là băm ở đích. W01 và W25 chỉ bản trên đĩa khi kiểm tra, kể cả phần chưa commit. Đã băm lại nguồn, tệp đích và blob Git. T12 lấy mốc lưu an toàn `98415fb` cho 15 tệp có chỉnh sửa, đối chiếu với [bảng gốc đợt 1](dot1_sha256.json).
- `external_sha256` ghi sáu notebook lịch sử W01 để ở nguồn, đầu vào T10 tại W07 và ZIP heating ở W25. [Phụ lục B](../../docs/refactor_plan.md#ma-bam) ghi các ZIP, NPZ và checkpoint khác. Bốn tệp trên 1 MB ở kho đã có từ main. Không nhập thêm tệp trên 1 MB, ZIP, NPZ hoặc bộ nhớ đệm.
- Không thay notebook có sẵn. `v23b_submission.ipynb` là tên tệp nộp **S23b**, nhánh dò thời gian khởi động từ S22. Nó thuộc dòng [S21–S24](../../docs/VERSIONS.md). Ba bản đã gỡ ở `f66b90d` vẫn vắng mặt trong sổ, registry và các gói policy.
- [Tạo notebook](../../tools/build_notebook.py) dùng chung bước ghép ô cho T1, T2, T5. Đã so với từng cách ghép cũ. Checkpoint T8, T9, T11 tính trước và T13 đọc chéo được giữa hai bản. Phần [đóng gói CPU](../../tools/track_bundle.py) cho bốn track khớp từng byte với `8e0a662` ở lần lượt 130, 155, 148 và 138 tệp starter-kit, cùng notebook đầu ra khi dùng chung băm đầu vào. Không suy ra toàn bộ ZIP nén trùng byte hay chạy được trên Kaggle.
- T8 khóa nhánh C ở 11 giờ và 2 K. Bảng nguồn của lần chấm chỉ tính các tệp có ở thời điểm đó. Đã đối chiếu toàn bộ mục `frozen` trong [biên nhận T8](../tracks/t8.json). T9 và T13 dùng cùng mã lập kế hoạch ban đêm.
- Hàm cập nhật thời tiết và ba phương thức tương ứng của v24 và H2 giống từng dòng trước khi gộp. [H2](../../hvac/policies/v23d_h2/policy.py) nay chỉ gắn tham số vào [khung v24](../../hvac/policies/v24_regime_tuned/policy.py). Khung này kế thừa v6. Không thay phép tính hay kiểu dữ liệu. T11 1,5 K dùng chung một lớp bọc. Bản nghiên cứu 0,5 K giữ riêng vì có biên nhận mã nguồn riêng.

## Kiểm thử ngoại tuyến

Dùng Python 3.12 của môi trường R2 với `-X utf8 -B`, tắt tự nạp plugin và cache pytest. Thư viện cma 4.6.0 được bổ sung trong thư mục cục bộ của worktree. Đọc dữ liệu EDA từ starter-kit ở W01 và đặt `T10_INPUT` trỏ đến `t10_input.zip` tại W07. Không sửa dữ liệu nguồn.

| Nhóm | Đạt | Lỗi | Không chạy vì cần simulator |
|---|---:|---:|---:|
| Mốc trước đợt 2 ở `f66b90d`, chỉ tests/ | 52 | 1 | 8 |
| Sau đợt 2, tests/ | 163 | 1 | 8 |
| Các gói v23c, lớp điều khiển bổ sung và phân tích lượt chạy | 121 | 0 | 0 |
| Controllers, iteration2, model, RL | 147 | 0 | 0 |
| Kiểm tra tổ hợp dev14 | 3 | 0 | 0 |
| ML HBD | 8 | 0 | 38 |
| Occupancy, phát lại quỹ đạo | 0 | 0 | 6 |
| **Tổng sau đợt 2** | **442** | **1** | **52** |

- [Lỗi EDA có sẵn](../../tests/eda/test_inspect_data.py#L92) do `building_0500/minneapolis_1` hiện diện trên đĩa ngoài danh sách huấn luyện. Giữ nguyên điều kiện kiểm tra. Trong tests/ không có bài bị đánh dấu skip. Đã loại tệp P2 trước khi thu thập. Các nhóm nghiên cứu chạy trong những lượt riêng, không cộng lại lượt chạy thử hay mốc đầu.
- Trong số 163 bài đạt, `test_deadline_and_child_failure` dùng tiến trình con giả thay cho Popen để kiểm tra hết hạn, lỗi và nối checkpoint. Chưa kiểm việc dừng tiến trình thật. 13 bài nghiên cứu thiếu đầu vào lúc đầu đã chạy lại với tệp dữ liệu đọc từ W01. ML HBD chạy với thư mục làm việc riêng. Các lệnh kiểm tra nhanh trong [README](../../README.md) không đòi hỏi dữ liệu của toàn bộ bảng.
- Ngoài bảng, đã kiểm T12 bằng verify, verify_p0, verify_p1 và máy chủ giả, đối chiếu bảng cặp T14, 16 biên nhận T15, 44 lượt và ba tệp kết quả heating. Đã kiểm băm đầu vào T10 và ba notebook ML HBD. Các bước này không đo lại điểm.

## Đối chiếu lệnh

[Kiểm thử từng byte](../../tests/hvac/test_v23_parity.py) kiểm cả hai mảng lệnh, hình dạng và kiểu dữ liệu. Mỗi dòng bên dưới khớp **2.016/2.016 bước và sau reset**, không dùng sai số. Bảng ghi 12 ký tự đầu SHA-256 của chuỗi lệnh trước reset.

| Bản | Đối chứng | SHA-256 lệnh |
|---|---|---|
| v6 | v6_rule | `8e0c7842a1cd` |
| v6 + T11 | Treatment trong gói CPU hồi phục v6 | `8e0c7842a1cd` |
| v23c | v23c_t6_g01_02 | `e183732ac1ca` |
| v23c + T11 | t11_v23c_1p5k | `e183732ac1ca` |
| v23d | v23d_h2_locked và v23d_t6_warm_t10_cold | `70fa738e4357` |
| v23d + T11 | t11_v23d_1p5k | `70fa738e4357` |
| v12 | v12_per_ahu_preheat | `6e6bf5ba21d0` |
| v15d | v15d | `8e0c7842a1cd` |
| v21 nhánh C | v21_weekend_flush | `8e0c7842a1cd` |
| H2 lắp từ tham số K2 | v23d_h2_locked | `70fa738e4357` |

Chuỗi giả có hai AHU, tám phòng, cảm biến NaN, giờ trống và ba lần H2 đổi bộ. Trên chuỗi này T11 chưa làm đổi lệnh nền. Sáu ca riêng buộc phòng đã nhận diện trống vào 14 giờ thứ Hai và thứ Sáu. Trên cả ba nền, T11 làm đổi lệnh thứ Hai, giữ lệnh thứ Sáu và khớp notebook ở cả hai tình huống. SHA-256 giống nhau chỉ phản ánh chuỗi quan sát đã thử.

- [T13 N2](../../tests/hvac/test_t13_submission.py) khớp 2.016 bước với mã nghiên cứu ghép trên cùng nền v23c trong notebook, có kích hoạt chọn phòng và kiểm tra reset. N0 và N1 cũng khớp 2.016 bước với v6 và v22 tương ứng.
- T12 P1 khớp từng byte 1.152 bước, gồm hai tình huống 576 bước và kiểm trạng thái dự phòng. Công cụ dựng v23c cho cùng SHA-256 `e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e`.
- 27 lớp trong registry đều nạp được, kể cả theo tên thư mục và bí danh. Đã ghép và nạp các ô nguồn Python của từng lớp. Sổ có thêm 12 mục notebook. Sinh lại sổ và kiểm FLOW không tạo khác biệt. [ML HBD](../../research/ml_hbd/) giải thích cách nạp ba mô-đun phụ thuộc của công cụ dựng fold v6.
- Đã kiểm cú pháp 511 tệp Python, đọc 157 JSON và 101 notebook. Không thấy đường dẫn máy cá nhân dùng làm đầu vào cố định trong mã Python. Đã kiểm 1.057 liên kết nội bộ trong Markdown, gồm 29 liên kết đến mục cụ thể trong tài liệu. Không thấy đích hỏng. Không truy vấn các liên kết mạng và tài khoản Kaggle.

## Các commit trước khi chốt báo cáo

- `96af87b` · Gom T1–T9, T11 tính trước và T13, dùng chung bộ ghi checkpoint và ghép notebook
- `e5971dd` · Gom T10, T11 phòng trống, T12, T14 và phần độc lập của T15
- `c44f7d0` · Cô lập thí nghiệm ML HBD pha 0–7, giữ giấy phép, trọng số và notebook
- `52134ee` · Giữ riêng bộ dò mô phỏng S21–S24 và năm notebook nguyên byte
- `b7ce98d` · Bổ sung cấu hình, kiểm thử và bằng chứng nghiên cứu còn thiếu ở main
- `235db7b` · Tách lịch sử, lưu trữ tài liệu cũ và nối lại nguồn T1–T15
- `8e0a662` · Đăng ký policy theo track, đối chiếu notebook và tách mã S21–S24 trong sổ
- `c1003a1` · Dùng chung phần đóng gói CPU của T8, T9, T11 và T13
- `83de88f` · Giữ đúng danh sách tệp đầu vào của biên nhận T8
- `400641e` · Dùng khung đổi bộ T10 cho H2 và giữ nguyên hai bộ tham số đã khóa

## Sau khi duyệt

Có thể **xem xét** dọn W14 (track/t3, `de70e93`) và W20 (track/t7, `1b2e8d7`) sau khi xác nhận không còn phiên làm việc cần dùng. Cả hai trùng đầu nhánh origin, không có thay đổi, tệp chưa theo dõi hoặc tệp bị Git bỏ qua tại lúc kiểm tra. Cần giữ các nguồn còn dữ liệu ngoài Git và kiểm tra lại trạng thái trước mọi quyết định dọn. Đợt này không xóa nhánh, worktree, stash hay dữ liệu nguồn. Không push, không merge và không mở PR.
