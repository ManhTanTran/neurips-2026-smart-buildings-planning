# Prompt Codex T11: đo trần của việc tính trước 1–3 giờ

Bạn là kỹ sư điều khiển HVAC, làm theo kiểu đo trước, tối ưu sau. Repo ở `.` (Windows, PowerShell). Trả lời và viết báo cáo bằng tiếng Việt UTF-8.

Làm tới hết **Bước 3**, rồi dừng và giao notebook. T11 **chỉ đo**, không xây bộ điều khiển mới và không tạo bài nộp.

## Câu hỏi cần trả lời

`v6_preflush` (Kaggle 0.00941, điểm càng thấp càng tốt) chọn lệnh rẻ nhất cho 5 phút tới. Nếu tại vài thời điểm trong ngày, policy biết trước hậu quả của lựa chọn tới hôm sau, điểm giảm được tối đa bao nhiêu?

**Bằng chứng hiện có:**
- T9 đo riêng việc trữ lạnh ban đêm: trần 0,784%, lợi dồn vào 15/72 đêm và một ca Fairbanks mùa hè chiếm gần 2/3 trần. T11 đo các giờ và cách can thiệp khác, không lặp lại các mức trữ lạnh của T9.
- T1 đã loại: lớp sưởi một nhịp rồi tắt AHU không kích hoạt lần nào trong 576 bước ở Fairbanks.
- MPC ở R6 dừng vì mô hình dự báo kém. T11 dùng chính simulator để thử phương án, nên kết quả không phụ thuộc chất lượng mô hình dự báo.

## Chạy ở đâu

**Mọi mô phỏng chạy trong notebook Kaggle CPU. Không chạy simulator trên máy này**, vì RAM không đủ. Trên máy chỉ viết mã, kiểm thử bằng dữ liệu giả, đóng gói và đọc kết quả tải về.

## Đọc trước

- `hvac/policies/v6_preflush/`, `hvac/policies/v1_modular/` (đặc biệt `schedule.py`, `dispatch.py`, `observer.py`), `hvac/registry.py`
- Nhánh `track/t9` trong worktree `~\.codex\worktrees\t9\neurips-2026-smart-buildings-planning`, chỉ đọc: `research/energy/{t9,t9_io,t9_session}.py`, `tools/build_t9_kaggle.py`, `notebooks/t9_k1.ipynb`, `tests/hvac/test_t9.py`, `reports/tracks/t9.md`. Dùng lại cách fork, khôi phục RNG đối lưu của Numba, checkpoint và đóng gói.
- Kịch bản `building_1015/minneapolis_2`: `~\.codex\worktrees\t6\neurips-2026-smart-buildings-planning\experiments\synthetic\t6\`, chỉ đọc. Đối chiếu SHA-256 với `reports/tracks/t6_synthetic_manifest.json` của nhánh `track/t6-kaggle`.

## Quy tắc

- Làm trong worktree riêng, nhánh `track/t11` tạo từ `main` mới nhất (`f26f181` hoặc sau đó). Chỉ lấy từng file cần thiết từ nhánh khác, không gộp cả nhánh.
- Không sửa `starter-kit/`, `v1_modular/`, `v6_preflush/` hay file của track khác. Không ghi `hvac/versions.json`, `docs/VERSIONS.md`, `docs/FLOW.md`, `docs/experiments/flow.json`.
- Không dừng tiến trình nào không do bạn tạo, kể cả T6, T9 và T10.
- Không dùng seed 17321, không dùng D5 hay `eval_suite`.
- Việc biết trước kết quả chỉ dùng để đo trần. Không đưa vào policy nộp.
- Không đọc hay in `kaggle_api.txt`. Không tự tải lên, chạy notebook hay nộp Kaggle.
- Commit trên `track/t11`, **hỏi trước khi push**.

## Bước 1. Policy có thể can thiệp tạm thời

Tạo lớp nghiên cứu `research/energy/t11_policy.py`, kế thừa `V6Policy`, **không đăng ký phiên bản HVAC**. Lớp nhận một phương án và thời hạn, hết hạn thì trở lại đúng v6.

`P0` là v6 không đổi và phải đi đúng đường mã của v6.

### Giờ tiện nghi, khi tòa có người

Can thiệp vào `low`, `high` mà `_targets` trả về. Luôn giữ `low ≤ high − 0,2 K`.

| Phương án | Thay đổi | Thời hạn |
|---|---|---|
| `C05-1`, `C05-3` | Hạ `high` 0,5 K, phòng mát hơn | 1 giờ, 3 giờ |
| `C10-1`, `C10-3` | Hạ `high` 1,0 K | 1 giờ, 3 giờ |
| `H05-1`, `H05-3` | Nâng `low` 0,5 K, phòng ấm hơn | 1 giờ, 3 giờ |
| `H10-1` | Nâng `low` 1,0 K | 1 giờ |
| `R03-1` | Nới cả hai phía 0,3 K, chấp nhận phạt tiện nghi nhỏ | 1 giờ |
| `Z` | Hạ `high` 0,02 K, **đối chứng nhiễu** | 1 giờ |

Nếu tòa trống theo logic v6, phương án không can thiệp.

### Trước giờ làm

| Phương án | Thay đổi |
|---|---|
| `S-60`, `S-30` | Cửa sổ khởi động mở sớm hơn 60 hoặc 30 phút |
| `S+30`, `S+60` | Cửa sổ khởi động mở muộn hơn 30 hoặc 60 phút |
| `Z` | Nâng `low` 0,02 K khi đã khởi động, đối chứng nhiễu |

Dịch đúng thời lượng khởi động do v6 tính, không đổi `lead_scale` đã học và không đổi cửa sổ xả gió sớm. Khởi động không được mở sau 06:00.

**Kiểm thử trên máy bằng quan sát giả:** P0 khớp từng byte lệnh với v6; phương án hết hạn đúng bước; `reset()` xóa mọi can thiệp; khởi động dịch đúng số phút.

## Bước 2. Cách đo

### Ca, 12 ca, seed người 72001

- `building_train_1`: atlanta_2, fairbanks_1
- `building_train_2`: atlanta_3, fairbanks_2, singapore_1
- `building_train_5`: denver_3, phoenix_1
- `building_train_7`: denver_5, fairbanks_7, phoenix_3, singapore_6
- `building_1015`: minneapolis_2

**Để dành, không chạy:** mọi ca của `building_train_4` và `building_train_8`, và các tòa để dành của T10 (1000, 1001, 1002, 1003, 1004, 1009, 1011, 1017, 1019, 1020, 1026).

### Hai quỹ đạo cho mỗi ca

Mỗi ca bắt đầu 06:00 Chủ nhật và chạy tới 06:00 thứ Bảy (1.728 bước).

1. **Nền:** v6 chạy liền mạch.
2. **Biết trước:** tại mỗi điểm quyết định, fork mọi phương án từ cùng trạng thái, chấm từng nhánh, rồi quỹ đạo chính **áp dụng phương án tốt nhất và chạy tiếp từ đó**. Chênh lệch tổng điểm giữa hai quỹ đạo là trần thực khi các quyết định nối nhau, nên không cộng trùng các cửa sổ chồng lấn.

### Điểm quyết định, thứ Hai tới thứ Năm

| Giờ | Phương án |
|---|---|
| 02:00 | P0, `S-60`, `S-30`, `S+30`, `S+60`, `Z` |
| 08:00, 11:00, 14:00 | P0 và toàn bộ bảng giờ tiện nghi |
| 16:00 | P0, các phương án 1 giờ và `Z` |

Thứ Sáu chỉ chạy theo v6 để đo hồi phục. Nếu khởi động của một ca có thể mở trước 02:00 (khi tính cả `S-60`), dời điểm quyết định của ca đó lên sớm hơn, ghi lại giờ dùng.

Mỗi nhánh chạy tới **09:00 ngày hôm sau**, để tính cả năng lượng khởi động sáng hôm sau.

### Chọn phương án

- Bỏ qua phương án có lệnh trùng P0 suốt cửa sổ. Ghi là "không tác dụng".
- Chỉ chọn phương án khác P0 nếu tổng điểm cửa sổ giảm nhiều hơn số lớn hơn giữa **0,1% điểm P0** và **|Δ của `Z`|** tại cùng điểm. `Z` không bao giờ được chọn.
- `Z` cho biết phần thay đổi chỉ do hệ chọn sang một điểm chạy khác. Nếu |Δ của `Z`| trung vị lớn hơn 0,1%, nêu rõ ngay đầu báo cáo.

### Fork và tính lặp lại

- Dùng đúng cách của T9: chụp và khôi phục trạng thái RNG đối lưu của Numba trong tiến trình con, nhánh con ghi file tạm, đổi tên nguyên tử và thoát bằng `os._exit(0)`.
- Chạy bằng tiến trình Python riêng, không fork từ kernel notebook. Đặt số luồng Numba, OpenMP, OpenBLAS và MKL bằng 1 trước khi import.
- Số ca song song bằng số nhỏ hơn giữa số CPU và RAM trống chia 3 GB, ít nhất 1.
- Checkpoint sau mỗi điểm quyết định. Khi tiếp tục, phát lại các phương án đã chọn và đối chiếu SHA-256 của lệnh. Giới hạn phiên 8 giờ.

### Kiểm tra bắt buộc ở đầu notebook

1. Chạy thử 4 bước để báo lỗi môi trường sớm.
2. P0 khớp từng byte lệnh với `v6_preflush` qua 576 bước trên `building_train_1/atlanta_2`.
3. Fork nhánh P0 ở điểm quyết định đầu tiên: lệnh, điểm và `occupancy_sha` phải trùng quỹ đạo nền tới hết cửa sổ.
4. Trong mọi điểm quyết định, `occupancy_sha` của các nhánh phải trùng nhau.

Sai bất kỳ mục nào thì dừng và ghi lý do.

### Dữ liệu cần lưu

`t11_decisions.csv`, một dòng cho mỗi điểm quyết định và phương án:
- **Biết trước lúc quyết định, chỉ từ quan sát và bộ nhớ policy:** giờ, thứ, nhiệt độ ngoài trời hiện tại và 24 giờ qua, nhiệt độ phòng thấp nhất, trung bình, cao nhất, ước lượng khối nhiệt, số người, diện tích, tải sưởi và làm mát hiện tại.
- **Nhãn:** điểm cửa sổ và Δ so với P0, tách tiện nghi, năng lượng, carbon; điện quạt, điện lạnh, gas; có được chọn không; có tác dụng không.
- **Trạng thái cuối cửa sổ:** chênh lệch so với P0 của nhiệt độ phòng trung bình và ước lượng khối nhiệt, để thấy phần lợi có phải chỉ là nợ nhiệt đẩy sang sau không.
- **Tương lai, tên cột bắt đầu bằng `sau_`:** nhiệt độ ngoài trời thực. Chỉ để phân tích.

`t11_cases.csv`: tổng điểm nền và biết trước của từng ca, ba thành phần, riêng thứ Hai–thứ Năm và riêng đoạn hồi phục thứ Sáu.

Đầu ra: `t11_result.json`, hai file CSV, `t11_checkpoint.zip`.

## Bước 3. Đóng gói rồi dừng

Kiểm thử trên máy bằng simulator giả: tiếp tục từ checkpoint cho cùng dãy lựa chọn, nhánh con lỗi được báo rõ, hết giờ không mất biên nhận.

Sau hai điểm quyết định đầu tiên, notebook in ước tính tổng thời gian và số phiên cần. Không tự giảm số ca.

Giao cho chủ dự án `t11_input.zip`, `notebooks/t11_lookahead.ipynb`, SHA-256 và hướng dẫn ngắn: tạo Dataset **riêng tư**, gắn vào notebook, chọn CPU, bật Internet, **Save & Run All**, tải đầu ra về. Gói không chứa token, `eval_suite`, D5, dữ liệu cá nhân hay các ca để dành.

**Dừng ở đây và chờ kết quả.**

## Bước 4. Đọc kết quả

Phân tích trên máy, không chạy simulator. Báo:

1. **Trần:** mức giảm tổng điểm của quỹ đạo biết trước so với nền, tính gộp và từng ca, có cả đoạn hồi phục.
2. **Độ tập trung:** số ca giảm từ 0,5% trở lên; phần trần nằm ở ca lớn nhất; trần khi bỏ ca đó.
3. **Giờ và phương án:** lợi đến từ điểm quyết định nào, phương án nào, khí hậu nào.
4. **Phương án cố định:** với mỗi giờ, luôn dùng một phương án thì Δ trung bình là bao nhiêu. Số này đo từng quyết định một, chưa phải vòng kín.
5. **Mức đoán được:** luật ngưỡng tối đa hai điều kiện, chỉ dùng dữ liệu biết trước, chọn và đo bằng cách bỏ ra từng tòa.
6. **Nhiễu:** phân bố Δ của `Z`.

| Trần gộp | Kết luận |
|---|---|
| Dưới 1% | Bỏ hướng tính trước |
| 1–3% | Chỉ đi tiếp nếu ít nhất 6/12 ca giảm từ 0,5%, và trần còn ít nhất 1% khi bỏ ca lớn nhất |
| Trên 3% | Đề xuất xây bộ tính trước, nếu phần lợi không nằm chủ yếu ở một ca |

Nếu một phương án cố định giảm ít nhất 0,3% và không làm khí hậu nào tăng quá 0,3%, đề xuất thử nó trước, vì rẻ hơn bộ tính trước.

**Dừng sau báo cáo.** Không tự xây bộ điều khiển.

## Sản phẩm

- `reports/tracks/t11.md` và `reports/tracks/t11.json`. Mở đầu bằng kết luận: xây hay bỏ, trần, số ca có lợi.
- Nêu rõ giới hạn: trần chỉ của các phương án đã liệt kê; chọn sau khi biết kết quả nên lạc quan hơn mức đạt được; một seed người; mỗi ca chỉ bốn ngày có quyết định; Minneapolis chỉ có một ca.
