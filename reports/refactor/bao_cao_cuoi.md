# Smart Buildings · Báo cáo cuối bước 4

Ngày 14/12/2026 · Nhánh `refactor/hop-nhat` · Mốc duyệt bước 3 `3936d5d` · Mã đã kiểm `248bad5`

**Kết luận.** Sáu bản chính khớp lệnh từng byte trên chuỗi thử. Cả 101 notebook khớp nguồn. Không phát hiện lỗi hồi quy trên phạm vi đã chạy. Dữ liệu W01 có thêm một ca ngoài danh sách huấn luyện. Xem phép đối chứng bên dưới.

**Dừng để chủ dự án duyệt.** Chưa push, chưa mở PR hay merge vào main. Không xóa nguồn, nhánh, stash hoặc worktree. Không chạy simulator hay truy cập tài khoản Kaggle. Đã fetch lại toàn bộ đầu nhánh. `origin/main` vẫn ở `8d7e4fa`. Nhánh refactor đi thẳng từ mốc này và không có merge commit.

> **Không công khai kho trước khi làm rõ quyền phân phối.** Giấy phép notebook của une-vie-à-viber **CHƯA XÁC MINH**. Ba bản dùng hằng số bên ngoài đã được gỡ ở `f66b90d` và vắng mặt trong cây hiện tại. Các commit cũ vẫn chứa chúng. Push cả nhánh sẽ chuyển cả lịch sử này đến nơi nhận. Đã giữ lịch sử theo yêu cầu.

## Kết quả có thể dùng

**v23c + T11 1,5 K** là bản chính. Bài 59840485 đạt **0.00934**, điểm tốt nhất trong các bản dùng hằng số do nhóm dò. Chủ dự án xác nhận bằng ảnh Kaggle. Các bài thử với hằng số bên ngoài không nằm trong sổ này.

- [Sổ phiên bản](../../docs/VERSIONS.md) phân biệt train, dev, K2, hồi phục và Kaggle public. [FLOW](../../docs/FLOW.md) lấy điểm từ [sổ JSON](../../hvac/versions.json). Giữ các bài H2 59853340, A 59854779, D1 59847507 và Early15 59849789 ở PENDING. Tệp nộp của H2 **chưa xác định**.
- [K2](../tracks/t10_k2p2t11.md) ghi v23d + T11 đạt 0.01021239 trên 11 ca, mỗi ca 7 ngày. Giảm 1,184% so với v6 và 0,203% so với H2, 8 thắng, 2 hòa, 1 thua, đạt 5/5 tiêu chí. Chưa có mã nộp hoặc điểm công khai cho bản ghép này. Hai tòa 1017 và 1011 từng tham gia chọn bộ ấm. [Phép đo 10 ngày](../tracks/t11_recovery.md) chỉ xét nền v6, lợi ích còn 0,096%.
- Không suy ra điểm mới từ kết quả nội bộ. [Báo cáo bước 3](buoc3.md) ghi nguồn các điểm và [biên nhận](../../docs/experiments/kaggle-results.md) giữ các bảng gốc. Quyết định đổi bản chính vẫn cần chủ dự án duyệt.

## Phần đã gom và phần để lại

| Nguồn | Kết quả và giới hạn |
|---|---|
| `origin/main@8d7e4fa`, `cleanup/repo@588319c` | Giữ mã chung và các báo cáo đã chốt. Chuyển 10 tài liệu cũ vào [kho lưu trữ](../../docs/archive/README.md), thêm 17 kế hoạch và prompt từ W01. Tách lịch sử các pha. |
| `track/t1@b3616bf`, `t2@1523da3`, `t3@de70e93`, `t4@ea3f78e`, `t5@cb2a9e9` | Giữ v11, v12, v15a–e và báo cáo T3, T4. Ba họ notebook dùng chung bước ghép ô. T3 và T4 dừng sau phân tích. |
| `track/t6@666e739`, `t6-kaggle@cf91502`, `t7@1b2e8d7` | Giữ kết luận T6 ở 166/180 lượt, bổ sung hỗ trợ Linux. Bộ g01-02 tạo v23c. T7 chỉ có phân tích. |
| `track/t8@29050d6`, `t9@15e4c62`, `t13@dc450bb` | Khóa T8 nhánh C theo biên nhận. Giữ một bản mã T9 cho T13. Dùng chung ghi checkpoint và tạo gói CPU với T11 tính trước. |
| `track/t10@db53c1a`, `t11@10416bc`, `t11-occupancy@05769d6` | H2 dùng bộ ấm v23c và bộ lạnh T10 trên khung v24. Tách T11 tính trước, bản nghiên cứu 0,5 K và lớp nới 1,5 K. Bỏ khóa, mã nền và trình dựng phụ thuộc các bản đã gỡ. Giữ đối chứng trong báo cáo lịch sử. |
| W10 `track/t12@17d5506`, W01 `codex/phase4-project-state@ac339b3`, `origin/track/t14@4fd342c` | Giữ mã T12, T14, các notebook và bảng gọn. Chỉnh đường dẫn T12. W01 cung cấp v23c, v23c + T11, cách đóng gói H2 thứ hai, cấu hình và kiểm thử. |
| `track/t15@1bc89cd` | Lấy riêng can thiệp, 16 biên nhận và báo cáo. Không đưa lại lớp nền, notebook nhúng hay gói chạy phụ thuộc bản đã gỡ. Chỉ kiểm giao diện trên v6. Chưa tái lập điểm. O dùng nhãn tương lai. |
| `origin/feat/ml-hbd-phase0-7@b2598ab` | Cô lập [ML HBD](../../research/ml_hbd/), giữ mô hình, 3 notebook và giấy phép. Giữ nguyên hai bản giấy phép Apache 2.0 của HBD. [Nguồn](../../hvac/policies/v0_baseline/SOURCE.md) ghi nmindui và phạm vi tham khảo. Không dùng MarkerHBD. |
| `origin/track/v21-v24-tung-ban@1223259` | Giữ nguyên tên 5 notebook S21–S24. S23b xuất phát từ S22. Không nhập lại 13 tệp trùng của nhánh v22-v24. |
| W23 `research/v23c_dev14@4ba2330`, W25 `research/v23c_heating@666e739` | Dùng lại kiểm tra tổ hợp của main. Giữ bằng chứng heating gọn, đối chiếu 44 lượt và ba tệp kết quả. Bỏ công cụ cá nhân, bản sinh trùng, ZIP và NPZ của các lượt chạy. |

[Chỉ mục T1–T15](../tracks/README.md) · [Kiểm kê theo tệp](../../docs/refactor_plan.md) · [Vị trí và SHA-256 dữ liệu ngoài Git](../../docs/refactor_plan.md#ma-bam)


## Kiểm thử trước và sau

Dùng Python 3.12 của môi trường R2, `-X utf8 -B`, tắt tự nạp plugin và cache pytest. Dữ liệu EDA đọc từ W01, đầu vào T10 từ W07. Các mốc sau dùng cùng cách loại 8 ca P2 trong `tests/hvac/test_parity.py` trước khi thu thập.

| Mốc | Đạt trong tests/ | Lỗi trong tests/ | Đạt ở nhóm nghiên cứu |
|---|---:|---:|---:|
| [Trước khi chép](dot1.md) | 29 | 1 | Chưa đo |
| Trước tách policy, đã lưu T12 và T14 | 39 | 1 | Chưa đo |
| Sau điều chỉnh đợt 1, `f66b90d` | 52 | 1 | Chưa đo |
| [Đợt 2](dot2.md), `497ab4b` | 163 | 1 | 279 |
| [Bước 3](buoc3.md), `3936d5d` | 175 | 1 | 279 |
| Bước 4, `248bad5` | **177** | **1** | **279** |

Lượt 13/13 ban đầu chỉ chạy hai tệp. Khi chưa trỏ EDA tới bộ dữ liệu, worktree mới có 19 ca đạt và 11 lỗi thiết lập. Bảng dùng mốc đã cấp dữ liệu để so cùng điều kiện.

**Kết quả với W01** gồm 456 ca đạt và 1 ca lỗi. Riêng `tests/` có 14 cảnh báo. Nhóm 279 gồm 121 ca nghiên cứu v23c và phân tích lượt chạy, 147 ca controllers, iteration2, model và RL, 3 ca tổ hợp dev14 và 8 ca ML HBD. Đã đối chiếu thêm 44 lượt heating với ba tệp kết quả. Không cộng lại các lượt chạy lặp.

**Lỗi có sẵn** ở [test_inspect_data.py](../../tests/eda/test_inspect_data.py) dòng 92. W01 có 31 thư mục kịch bản. Bản Git của starter-kit ở `1fb75606d12e016463fbc63de704967c5b2bf9d5` có 30. Phần chênh duy nhất là `building_0500/minneapolis_1`. Giữ nguyên thư mục này và điều kiện kiểm thử.

**Đối chứng bằng dữ liệu đã ghim.** Đọc trực tiếp 303 blob của starter-kit từ Git vào thư mục tạm trong worktree, kiểm tra mã đối tượng trước và sau chạy. Chỉ chuyển gốc dữ liệu của hai mô-đun EDA sang bản tạm, giữ cách cô lập T10 và danh sách loại trừ. `tests/` đạt **178/178**, còn 14 cảnh báo. Lỗi EDA biến mất khi dùng đúng bộ đã ghim. Không sửa starter-kit, không cộng 178 ca này vào tổng của W01.

**Phạm vi chưa kiểm** gồm 52 ca cần simulator, trong đó có 8 P2, 38 ML HBD và 6 ca phát lại quỹ đạo occupancy. Với `test_deadline_and_child_failure`, dùng tiến trình con giả để thử hết hạn, lỗi và nối checkpoint. Chưa xác nhận dừng tiến trình thật. Không chạy máy chủ Kaggle, dựng qua P2 hay chấm lại các thí nghiệm.

## Đối chiếu lệnh từng byte

[Kiểm thử](../../tests/hvac/test_v23_parity.py) so tập khóa, kiểu dữ liệu, kích thước và byte của mỗi mảng lệnh liên tục và rời rạc, cả lệnh đầu sau reset. Dùng 2 AHU, 8 phòng, quan sát float32 trong 7 ngày, có giờ trống, cảm biến phòng NaN và mất một hoặc cả hai cảm biến ngoài trời. H2 đổi bộ ba lần. Không có bước dùng lệnh dự phòng do ngoại lệ. Không có sai khác buộc hoàn nguyên.

| Policy | Notebook hoặc lớp tham chiếu | Bước khớp | Reset | 12 ký tự đầu SHA-256 lệnh |
|---|---|---:|---|---|
| v6 | v6_rule | 2.016/2.016 | Đạt | `8e0c7842a1cd` |
| v6 + T11 | Treatment trong t11_recovery_v6-t11 | 2.016/2.016 | Đạt | `8e0c7842a1cd` |
| v23c | v23c_t6_g01_02 | 2.016/2.016 | Đạt | `e183732ac1ca` |
| v23c + T11 | t11_v23c_1p5k | 2.016/2.016 | Đạt | `e183732ac1ca` |
| v23d | v23d_h2_locked và v23d_t6_warm_t10_cold | 2.016/2.016 mỗi tệp | Đạt | `70fa738e4357` |
| v23d + T11 | t11_v23d_1p5k | 2.016/2.016 | Đạt | `70fa738e4357` |

- Hai tệp H2 là hai cách đóng gói cùng policy. Hai ca mới kiểm H2 và H2 + T11 với đầu vào float64 để biểu diễn đúng các ngưỡng. Khởi tạo ở 268,15 K chọn ấm, ngay dưới chọn lạnh. Khi đặt trung bình đúng 266,15 K hoặc 270,15 K, giữ bộ hiện tại. Chỉ chuyển khi vượt biên và đủ hai số đo. Đã kiểm cả trường hợp mất cảm biến và reset.
- Trên chuỗi dài, T11 cho cùng lệnh với từng nền. Sáu ca riêng khởi tạo phòng đã nhận diện trống. Lúc 14 giờ thứ Hai, T11 nới 1,5 K và đổi lệnh trên cả ba nền. Lúc 14 giờ thứ Sáu, lệnh giữ nguyên. Cả sáu đều khớp tham chiếu. Kết quả giới hạn ở đầu vào đã thử.
- v12, v15d, v21 nhánh C và H2 lắp từ K2 đều khớp 2.016 bước và reset. Mã băm lệnh rút gọn lần lượt là `6e6bf5ba21d0`, `8e0c7842a1cd`, `8e0c7842a1cd` và `70fa738e4357`. [T13-N2](../../tests/hvac/test_t13_submission.py) khớp 2.016 bước. Kết quả 1.152 bước T12 P1 thuộc đợt 2, chưa đo lại ở bước này.

## Tính toàn vẹn và khả năng sử dụng trên máy khác

**Notebook.** [Bảng đối chiếu 101 tệp](buoc4_notebooks.csv) ghi đường dẫn, nguồn và SHA-256 đầy đủ. Nội dung trên đĩa, blob Git và bản gốc đều khớp. Có 52 tệp kế thừa từ main và 49 tệp bổ sung, gồm 10 từ W01, 6 từ W10 và 33 từ các commit nguồn. [Danh mục nộp](../../kaggle_submission/README.md) bao gồm 46 tệp trong kaggle_submission và gói CPU hồi phục v6 + T11. Đã dựng lại v23c ở thư mục tạm, trùng byte và khớp `e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e`. Băm mốc của bản đã gỡ cũng khớp ở W01 khi đọc tại chỗ. Không nhập lại tệp.

**Nguồn.** Đã đối chiếu 79 mục [đợt 1](dot1_sha256.json) với nguồn và mốc `f66b90d`, 602 mục [đợt 2](dot2_sha256.json) với nguồn và mốc `400641e`. So với mốc tương ứng, 15 tệp T12 được chỉnh ở đợt 2 và 10 tài liệu ML HBD được sửa liên kết ở bước 4. Các bảng băm cũ giữ nguyên để truy vết. Không thay policy, notebook, báo cáo track hoặc kế hoạch kiểm kê trong bước 4.

| Phép kiểm | Kết quả |
|---|---|
| Đăng ký, import và đóng gói | Nạp được 27 policy cùng các ô Python đã ghép. Kiểm tra tĩnh các đường dẫn import nội bộ theo từng dự án, không thấy thiếu đích. Chưa thực thi mọi mô-đun phụ thuộc môi trường bên ngoài. |
| Cú pháp và đồng bộ | Biên dịch 513 tệp Python, đọc 157 JSON và 101 notebook. Sinh lại 18 đầu ra không đổi byte. Cả hai lệnh kiểm sổ và FLOW đều đạt. |
| Liên kết | Đã kiểm **1.397** đích nội bộ trong Markdown, gồm **34** liên kết tới mục cụ thể. Không thấy đích hỏng. Đã rà thêm liên kết máy cũ ngoài những gì trình phân tích Markdown nhận diện. Chưa kiểm khả năng truy cập qua mạng. |
| Đường dẫn máy cá nhân | Còn 4 dòng trong 3 tài liệu lưu trữ và 47 dòng trong 5 JSON ghi lịch sử chạy đã có trên main. Mã Python có một phép kiểm loại trừ đường dẫn máy cá nhân. Hai tệp cấu hình P2 bên dưới cần xử lý riêng nếu tái lập. |
| Dung lượng | Bốn tệp trên 1 MB đều có sẵn trên main và giữ nguyên. Tệp thêm lớn nhất là `research/t12/t12_buoc1_cpu.ipynb` với 889.836 byte. Không thêm ZIP, NPZ hoặc cache. Vị trí và SHA-256 của dữ liệu ngoài kho nằm trong [phụ lục B](../../docs/refactor_plan.md#ma-bam) và bảng đợt 2. |
| Dữ liệu nhạy cảm và khoảng trắng | Đã quét trước mỗi commit. Quét thêm 724 tệp thêm hoặc đổi trước báo cáo bằng mẫu nhận diện và kiểm chuỗi có entropy cao, không thấy dấu hiệu bí mật. Bước 4 đạt `git diff --check`. So toàn nhánh với main, khi bỏ qua CR cuối dòng còn 39 cảnh báo về khoảng trắng hoặc dòng trống cuối tệp trong 35 tệp nhập từ nguồn. Giữ nguyên để bảo toàn dấu vết. |

- Trong 135 liên kết máy cũ của ML HBD, đã chuyển 92 sang đường dẫn tương đối, 25 sang starter-kit ở commit đã ghim và 4 sang nhánh ML ở `b2598ab`. Đã kiểm đích theo Git. Với 14 đầu ra thí nghiệm vắng mặt trong Git, ghi lại vị trí dạng văn bản. Cũng đã sửa ví dụ EDA để dùng đường dẫn tương đối.
- [Cấu hình P2](../../experiments/occupancy/p2/scenarios/building_0815/minneapolis_2/) còn 4 dòng đường dẫn cũ trong `config.gin` và `config.yaml`. Hai tệp này đã khóa băm. Muốn chạy trên máy khác phải chuẩn bị dữ liệu và dựng cấu hình riêng. Không sửa hiện vật gốc.
- Bốn tệp lớn là `reports/eda/figures/weather_windows.png`, `reports/eda/figures/weather_windows.svg`, `reports/tracks/dev14_G_cases.csv` và `reports/tracks/v23c_p0_1015/room27.csv`.

## Đề xuất sau khi duyệt

Có thể cân nhắc dọn **W14** (`track/t3@de70e93`) và **W20** (`track/t7@1b2e8d7`), sau đó mới xét hai nhánh cục bộ tương ứng. Tại lúc kiểm, cả hai trùng đầu nhánh origin, sạch cả tệp chưa theo dõi và tệp bị Git bỏ qua. Cần xác nhận không có phiên nào đang dùng và kiểm lại trạng thái ngay trước khi dọn.

Giữ W01, W10 và W25 vì còn thay đổi cục bộ. Giữ W07, T4 và T6 vì còn dữ liệu bị Git bỏ qua. Giữ các nhánh chưa đồng bộ với origin. Chưa thực hiện bất kỳ thao tác dọn nào. Việc push và mở PR chờ chủ dự án quyết định riêng.

## Commit cục bộ theo thứ tự

| Commit | Công việc |
|---|---|
| `e80ad01` | Kiểm kê các nhánh và lập kế hoạch hợp nhất Smart Buildings |
| `98415fb` | Lưu nguồn chưa commit của họ v23, T12 và mã T14 |
| `8d147bb` | Giữ hai cách đóng gói H2 và notebook đối chiếu T11, ghi cảnh báo giấy phép |
| `0cb7124` | Tách policy v23 và T11 1,5 K kèm đối chiếu từng byte trên 2.016 bước |
| `171f1c7` | Đăng ký v23 và T11, sinh sổ kết quả và ghi mốc kiểm thử đợt 1 |
| `f66b90d` | Gỡ ba bản dùng hằng số bên ngoài và chọn v23c + T11 làm bản chính |
| `96af87b` | Gom T1–T9, T11 tính trước và T13, dùng chung bộ ghi checkpoint và ghép notebook |
| `e5971dd` | Gom T10, T11 phòng trống, T12, T14 và phần độc lập của T15 |
| `c44f7d0` | Cô lập thí nghiệm ML HBD pha 0–7, giữ giấy phép, trọng số và notebook |
| `52134ee` | Giữ riêng bộ dò mô phỏng S21–S24 và năm notebook nguyên byte |
| `b7ce98d` | Bổ sung cấu hình, kiểm thử và bằng chứng nghiên cứu còn thiếu ở main |
| `235db7b` | Tách lịch sử, lưu trữ tài liệu cũ và nối lại nguồn T1–T15 |
| `8e0a662` | Đăng ký policy theo track, đối chiếu notebook và tách mã S21–S24 trong sổ |
| `c1003a1` | Dùng chung phần đóng gói CPU của T8, T9, T11 và T13 |
| `83de88f` | Giữ đúng danh sách tệp đầu vào của biên nhận T8 |
| `400641e` | Dùng khung đổi bộ T10 cho H2 và giữ nguyên hai bộ tham số đã khóa |
| `497ab4b` | Chốt báo cáo đợt 2 và lưu SHA-256 đối chiếu 602 tệp nguồn |
| `b792ecc` | Thống nhất sổ HVAC và sinh README, VERSIONS, FLOW cùng danh mục Kaggle |
| `7b7be06` | Kiểm tra sổ với biên nhận, bảng T6, dev_14, K2 và bản dựng ngoại tuyến |
| `3936d5d` | Ghi nguồn điểm, giới hạn đối chiếu và kết quả kiểm thử bước 3 |
| `8cfd3a6` | Sửa 135 liên kết máy cũ trong tài liệu ML HBD và ví dụ đường dẫn EDA |
| `248bad5` | Kiểm tra H2 và H2 + T11 tại hai biên trễ, khi thiếu cảm biến và sau reset |

Commit kế tiếp chỉ chứa báo cáo này và bảng SHA-256 notebook. Tra mã commit đó bằng `git log -1 --oneline -- reports/refactor/bao_cao_cuoi.md`.
