# v23c_margin · Biên làm mát và phục hồi nhiệt

**Kết luận ngày 14/12/2026 — sửa D1 trước khi cân nhắc triển khai, dừng D2 ở cấu hình này.** D1 giảm điểm trên 16/20 lượt và 9/10 tòa tính trung bình hai seed, nhưng vi phạm ngưỡng tiện nghi T6 ở 3 lượt. Giữ v23c làm đối chứng. Chưa có dev_14 hoặc điểm public của D1. Điểm 0,00936 thuộc g01-02.

## Kết quả Kaggle CPU

[Notebook đã chạy](https://www.kaggle.com/code/nv101010/v23c-margin-cpu) hoàn tất chế độ confirm. [JSON tổng hợp và từng cặp](v23c_margin.json) lấy nguyên từ ZIP. Δ bằng ứng viên trừ tham chiếu, âm là tốt hơn.

| Tập và so sánh | Tham chiếu | Ứng viên | Δ × 10⁶ | Δ % | Thắng |
|---|---:|---:|---:|---:|---:|
| Sàng D1 − v23c | 0,014801462 | 0,014796815 | −4,647 | −0,03139 | 3/4 |
| Sàng D2 − v23c | 0,014801462 | 0,014802489 | +1,027 | +0,00694 | 2/4 |
| Sàng D2 − D1 | 0,014796815 | 0,014802489 | +5,674 | +0,03834 | 1/4 |
| Train D1 − v23c | 0,014564224 | 0,014555231 | −8,993 | −0,06175 | 16/20 |
| Train bỏ lượt sàng | 0,014504915 | 0,014494835 | −10,080 | −0,06949 | 13/16 |
| Trọng số T6 theo v23c | 0,014564224 | 0,014551961 | −12,264 | −0,08420 | 16/20 |

D1 được khóa sau sàng. Δ trung bình trên 20 cặp gồm energy −4,835, carbon −1,826 và comfort −2,332, cùng đơn vị 10⁻⁶ điểm. Khoảng bootstrap ghép 95% theo tòa là [−16,420, −2,072] × 10⁻⁶. Bỏ Denver 1007, tòa có lợi nhất, còn −6,668 × 10⁻⁶. Với 16 lượt ngoài sàng, khoảng là [−18,257, −0,348] × 10⁻⁶. Cả hai tập đều thuộc train. Bootstrap mô tả độ nhạy theo tòa, chưa hiệu chỉnh việc chọn D1 sau sàng.

### Độ ổn định của D1

| Tòa và thời tiết | Δ × 10⁶ seed 73001 | Δ × 10⁶ seed 73002 |
|---|---:|---:|
| 1005 singapore_1 | −3,306 | −2,764 |
| 1007 denver_3 | +5,122 | −64,973 |
| 1008 fairbanks_2 | −3,513 | −0,007 |
| 1010 phoenix_3 | +1,290 | −2,883 |
| 1011 singapore_3 | −0,567 | −0,780 |
| 1012 atlanta_3 | −7,382 | −14,761 |
| 1014 fairbanks_1 | −55,092 | +30,420 |
| 1015 minneapolis_2 | −11,927 | +29,563 |
| 1017 phoenix_4 | −4,515 | −21,655 |
| 1021 fairbanks_2 | −14,730 | −37,406 |
| Trung bình | −9,462 | −8,525 |

Mỗi seed thắng 8/10. Lượt xấu nhất là 1014/fairbanks_1 seed 73002 (+0,0978%). Minneapolis 1015 là tòa duy nhất có trung bình xấu hơn. Hai lượt lạnh này đều giảm phạt tiện nghi nhưng tăng tổng điểm. Ba lượt vi phạm quy tắc tiện nghi lại nằm ở 1011/singapore_3 cả hai seed và 1017/phoenix_4 seed 73001. Cả ba giảm tổng điểm nhờ tiết kiệm năng lượng và carbon.

### Cơ chế và chi phí trả lại

- Nền v23c có tổng chi phí 06–10h trung bình 10,56852 mỗi lượt. D1 tăng lên 10,58627. Energy tăng 0,02032 và carbon tăng 0,00348, lớn hơn mức giảm phạt tiện nghi 0,00606. K·phút nóng tăng từ 9.439,91 lên 9.459,74. Chưa có bằng chứng rằng siết biên đầu ca giảm điểm buổi sáng.
- Ngoài giờ sau ca đầu, tổng chi phí giảm 0,00202 mỗi lượt. Bốn giờ đầu các ngày làm việc tiếp theo tăng 0,01459. Hai thước đo sáng có giao nhau. Điểm cả lượt đã tính tất cả các bước. Nên thử riêng việc nới biên muộn và kiểm tra lại rủi ro tiện nghi trước khi tiếp tục với D1.
- Tổng K·phút nóng tăng 1.321,58 mỗi lượt, gồm 484,98 trong giờ tiện nghi và 836,60 ngoài giờ. Chỉ số này đếm mọi phòng, còn phạt tiện nghi dùng reward chính thức. Công suất quạt trung bình tăng 1,56 W và công suất lạnh giảm 16,92 W.
- D1 đổi biên 806.071/806.343 phòng-bước đủ điều kiện. Trung bình tỷ lệ chạm giới hạn theo lượt là 54,25%. D2 chỉ có 24.923/120.010 phòng-bước hoạt động đủ lịch sử, đổi biên 24.481 lần, tỷ lệ chạm giới hạn trung bình 83,07%. Cả hai đều đổi lệnh trên mọi lượt so với nền. D2 kém D1 trên sàng dù giảm 155,93 K·phút nóng mỗi lượt. Chưa chấm D2 trên 20 cặp.
- Tổng thời gian đo 44 lượt là 4,439 giờ, không gồm cài đặt và đóng gói. Trên 20 cặp, v23c mất 362,05 giây/lượt và D1 mất 365,62 giây/lượt. Thời gian policy gồm ghi chẩn đoán nội bộ lần lượt là 3,357 và 3,372 ms/bước.

### Kiểm tra nguồn và dữ liệu

Bản gửi ở `notebooks/v23c_t6/D_margin.ipynb` đổi smoke thành confirm, đặt MPLBACKEND=Agg và PYTHONUNBUFFERED=1. Gói mã nhúng khớp bản worktree commit 2b02fee và version trong 44 biên nhận, SHA-256 `d5cc30041f40d9d6ff064ae02a6c7be733b56f45af0d59ed5624286dbf16eae3`.

ZIP cục bộ `experiments/v23c_margin/output/v23c_margin.zip` trong worktree, SHA-256 `b4f7e2e5a80f58508e8dbb2f21b85d7f7f3e49b22f5aac41ea7671a6f3c1a4a1`. ZIP và log Kaggle nằm ngoài Git. Đã đối chiếu tám tham số, khóa 12 lượt sàng, bảng CSV với 44 JSON, SHA từng log, 88.704 bước, thành phần reward, ghép seed và hai SHA nguồn, tính lại chỉ số từng lượt, Δ, trọng số T6 và bootstrap 20 cặp. Không có lượt thiếu hoặc trùng.

## Chạy trên Kaggle CPU

Mở `notebooks/v23c_margin.ipynb` dưới dạng notebook riêng tư, bật Internet và chạy các cell từ đầu. Kernel cần NumPy, PyYAML, IPython, pip và Git. Notebook nhúng mã, giấy phép, manifest T6, test và phần cần dùng của bộ chấm. Cell cài đặt tải starter-kit commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`, dùng uv 0.11.0, Python 3.12.13 và uv.lock với frozen. Không cần gắn repo. Các kịch bản train được sinh lại trên Kaggle, kiểm tra SHA thời tiết, YAML tòa và kịch bản trước khi chạy. Chấp nhận LF hoặc CRLF cho đầu vào văn bản của Windows.

| STAGE | Phạm vi | Mục đích |
|---|---|---|
| smoke | 1010/phoenix_3, 96 bước × 3 | Kiểm tra kỹ thuật riêng, không đưa vào train |
| screen | 1010/phoenix_3, 1011/singapore_3, 1012/atlanta_3, 1015/minneapolis_2, seed 73001, 2.016 bước | Chạy hết nền trước, rồi D1 và D2. Tách D2−D1 |
| confirm | 10 ca theo training_set T6 gồm 1014/fairbanks_1 × 73001 và 73002, 2.016 bước | Khóa một ứng viên rồi hoàn thành 20 cặp. Dùng lại bốn cặp sàng, báo riêng 16 cặp còn lại |
| dev | 14 cặp × 71004, 8.640 bước | Sau confirm, báo riêng. DEV trỏ tới gốc chứa configs/research_iteration_2/splits-v2.yaml và experiments/research-iteration-2/scenario-preflight-v1 với biên nhận D2–D4 và scenarios |

Đổi STAGE và chạy lại. confirm tự thực hiện screen nếu thiếu. BUDGET giới hạn số lượt **mới**, 0 chạy hết. Đặt lô nhỏ nếu hạn chế thời gian. Mỗi lượt hoàn tất có JSON và CSV.gz. Nếu bị ngắt giữa lượt, chạy lại toàn bộ lượt đó. Tải `/kaggle/working/v23c_margin.zip` sau từng lô, gắn lại làm input ở phiên mới và đặt RESUME bằng đường dẫn ZIP. Chỉ dùng ZIP của chính lần chạy cùng mã. Không gộp lượt khác phiên bản hoặc log sai SHA. Kiểm tra stage và complete trong summary.json. cases.csv liệt kê các lượt của quy trình hiện tại.

## Đối chứng và giả thuyết

Nhánh research/v23c_margin từ 666e739. run_t6_train.py chuyển hvac:v20 cho tune_v16.run_one, hàm này tạo lớp con với thuộc tính từ params. policy.py làm tương tự với tám số trong đề, in và kiểm tra trên từng instance. t6.json xác nhận nhãn và điểm, SHA manifest khớp. Không có candidates/g01-02.json trong worktree để xác minh độc lập các số. Bật nền bằng arm="v23c" hoặc enabled=False.

V20Policy kế thừa V6Policy. PreflushControl gọi tiếp qua RulePreflush, V3Policy, CmaConstants, V2Policy và ModularHbdPolicy tới HbdSchedule. V2 cập nhật trạng thái tăng áp, v6 kiểm tra preflush trước khi Margin nhận cận. Dispatch vẫn đi qua v6, v2 rồi HbdDispatch. Observer gốc cập nhật noise từ sai số dự báo và lưu cảm biến trễ một bước trong seen. Không chỉnh lead, observer, preflush, sưởi hoặc nhánh phòng trống.

- Biên nền m = clip(BASE_MARGIN + MARGIN_SIGMA × noise, BASE_MARGIN, 0,50 K). Mục tiêu phía nóng bằng cận tiện nghi trên trừ biên. Chỉ can thiệp khi now, engaged, còn người nếu có cảm biến, ngày làm việc và zone chưa released.
- D1 cộng 0,025 K trong bốn giờ đầu tính từ day_start, sau đó trừ 0,015 K. Đây là giả thuyết thử nghiệm.
- D2 giữ nguyên v23c đến khi có hai sự kiện nóng đã về vùng tiện nghi trong từng phòng. Dùng trung bình mũ hệ số 0,3, khởi tạo bằng sự kiện đầu, bỏ sự kiện bị ngắt. Lấy r lớn hơn giữa thời lượng chia 15 phút và tích phân vượt cận chia 3 K·phút. Cộng vào D1 lượng 0,06 × (r − 1), chặn từ −0,04 đến +0,05 K. D2−D1 bao gồm cả thời gian chờ dữ liệu.
- Giới hạn thay đổi phần hiệu chỉnh 0,01 K mỗi bước, vùng chết 0,003 K. Chặn biên cuối theo sàn gốc, trần và khoảng cách tối thiểu 0,001 K với cận sưởi. Biên nền vẫn chạy theo noise. Trả ngay về gốc khi mất điều kiện. Không dùng điểm, lịch tương lai hay trạng thái simulator để ra lệnh.

## Đọc và đánh giá

Mỗi lượt tính abs(mean(reward)), sau đó trung bình đều. Ghép case, seed, steps, initial_sha, occupancy_sha. Δ âm tốt hơn, % tính trên trung bình tham chiếu. summary.json có chênh lệch energy, carbon, comfort, số thắng, lượt xấu nhất, trung bình theo tòa và Δ khi bỏ tòa tốt nhất. Bootstrap ghép 5.000 mẫu theo tòa khi có ít nhất tám tòa, giữ các seed và kịch bản cùng tòa. selected đánh dấu đúng lượt sàng. Nhóm unused vẫn là train, có thể trùng tòa.

Chọn Δ trung bình thấp nhất trong các nhánh thực sự đổi lệnh, hòa ưu tiên D1. Khóa mã, tham số và SHA log sàng trong lock.json kể cả khi cả hai kém nền để đo rủi ro. Nếu không đổi lệnh, kiểm tra now → active → events → ready → limited/slew → changed → action_sha trước khi chỉnh tham số. Không coi thắng sàng là bằng chứng triển khai.

Tách t6_v23c theo hàm winter_weights của dự án, chuẩn hóa mùa đông đóng góp 40% điểm nền **v23c**. Đếm vi phạm nếu tăng comfort lớn hơn 25% tiết kiệm energy + carbon. Mốc lịch sử 0,0145785855 và 4/20 vi phạm trong t6.json dùng trọng số từ v20 mặc định. Thiếu biên nhận nền lịch sử từng lượt nên không so trực tiếp hai thang này.

Log từng bước ghi biên nền và mới theo thứ tự policy.zones, thống kê sự kiện, số phòng đủ điều kiện, chạm giới hạn và đổi biên. Biên ở phòng không đủ điều kiện là biên tham chiếu theo noise. limit_rate và slew_rate chia theo số phòng-bước ready. hot_k_min cộng vượt cận làm mát theo setpoint bộ chấm trên mọi phòng × 5 phút, không nhân số người. comfort là thành phần phạt chính thức. fan_w và cooling_w là công suất điện trung bình. morning_* đo riêng 06–10h theo đồng hồ. after_cost cộng −reward ngoài giờ từ sau ca đầu, gồm cuối tuần. next_cost cộng −reward trong bốn giờ đầu các ngày tiện nghi tiếp theo, bỏ ngày đầu. Các cửa sổ là chẩn đoán có thể chồng lấn, không cộng vào điểm cả lượt. Xem cả số bước, seconds và policy_ms mỗi bước.

Chỉ cân nhắc giữ nếu tổng điểm giảm bền qua seed, bỏ tòa tốt nhất vẫn có lợi, phạt tiện nghi và thời gian chấp nhận được. Kiểm tra riêng Fairbanks và lượt tệ nhất. Nếu lợi ích tập trung hoặc bị trả lại sau giờ, cần sửa. Nếu không giảm điểm và tăng rủi ro, dừng. Chờ dev độc lập khi có dữ liệu. Không suy diễn public.

## Kiểm tra local

Chạy từ gốc worktree với Python, NumPy và nbformat để đóng gói.

```powershell
python -X utf8 -m unittest research.energy.v23c_margin.test_v23c_margin research.energy.v23c_margin.test_v23c_margin_metrics
python -X utf8 research/energy/v23c_margin/build.py
```

Đã kiểm tra cú pháp mọi cell và nbformat. Đã chạy cell cấu hình và khởi tạo trong thư mục tạm sạch bằng Python 3.12.13, NumPy 2.5.5, PyYAML 6.0.4. 9 test giả đạt gồm parity khi tắt, reset, tải hỗn hợp, lịch 09h, nhiễu cao, chuyển giờ, released, phòng trống, ngày nghỉ, phục hồi, ghép cặp, ghi log và chạy tiếp sau lô. Hai test tích hợp chỉ chạy trong gói giải nén. Phần mô phỏng chạy riêng trên Kaggle như mô tả ở đầu báo cáo.
