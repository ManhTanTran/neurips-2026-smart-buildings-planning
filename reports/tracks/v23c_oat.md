# H · Dự báo nhiệt độ ngoài trời trước khi thông gió

**Giữ v23c.** Xu hướng giảm dần hạ MAE dự báo 30 phút gần khởi động từ 0,325 xuống 0,243 K. H không đổi bất kỳ lệnh nào trong 40.320 bước ghép cặp. Không có bằng chứng tiết kiệm hoặc cải thiện tiện nghi với luật này.

## Phép thử

[Kaggle CPU riêng tư, phiên bản 1](https://www.kaggle.com/code/tung12122006/v23c-oat-cpu/versions/1) đã hoàn tất. [Notebook](../../notebooks/v23c_oat.ipynb) dùng starter 1fb75606d12e016463fbc63de704967c5b2bf9d5, Python 3.12.13 và uv.lock. Mỗi lượt có tiến trình mới, không dùng dữ liệu vượt ngoài episode cho dự báo. Simulator dựng ca theo manifest T6. Bộ dự báo chỉ nhận OAT trung bình theo phòng và cờ gần khởi động để phân nhóm sai số. Không tra thời tiết, nhận diện ngày hay suy đoán ngày nghỉ.

Cùng cách nạp lớp con như run_t6_train → tune_v16.run_one, [policy.py](../../research/energy/v23c_oat/policy.py) in và assert tám tham số g01-02 trên từng instance. V20 kế thừa V6, PreflushControl gọi V2 qua V3 rồi HbdSchedule. Dispatch dùng kế hoạch gió ngoài của v6 nếu khả thi, nếu không qua V2 và HbdDispatch. H chỉ thay quyết định trong _choose_preflush. Luật sưởi, observer, lead, margin và chốt an toàn giữ nguyên. Cờ enabled=False trả về v23c, đã kiểm tra lệnh trên dữ liệu giả.

[Biên nhận T6](t6.json) xác nhận g01-02, public 0,00936, seed, SHA manifest và số bước. Biên nhận không chứa tám giá trị nên dùng đúng bộ được giao. Điểm T6 0,0145785855 có trọng số theo nền v20 để mùa đông đóng góp 40%. Không có đủ điểm v20 từng lượt trong biên nhận để tái lập trọng số đó. Bảng dưới tính đều theo yêu cầu, không suy diễn public.

## Điểm và thay đổi hành động

Sàng 1015/minneapolis_2, 1014/fairbanks_1, 1010/phoenix_3, 1011/singapore_3 với seed 73001. Chỉ có một cấu hình H định trước. Khóa SHA mã và tám log sàng trước xác nhận, dùng lại toàn bộ lượt sàng. Tổng 10 ca × 2 seed (73001, 73002) × 2 controller × 2.016 bước = 80.640 bước. Đã xác minh SHA log, ghép case, seed, steps, initial_sha, occupancy_sha và tính lại abs(mean(reward)) từng lượt trước khi trung bình đều.

| Tập | Cặp | v23c | H | Δ H − v23c |
|---|---:|---:|---:|---:|
| Sàng | 4 | 0,0216844072 | 0,0216844072 | 0 |
| Ngoài sàng | 16 | 0,0127841786 | 0,0127841786 | 0 |
| Toàn bộ | 20 | 0,0145642243 | 0,0145642243 | 0 |

Ngoài sàng gồm cả seed mới của bốn ca sàng. Điểm thấp hơn tốt hơn. Hai bên có cùng energy 0,0062493487, carbon 0,0079043953, comfort 0,0004104803. Cả 20 cặp đồng hạng về Δ, cùng action_sha. Điểm cao nhất 0,0380862305 ở 1015/minneapolis_2 seed 73002.

Chỉ Phoenix 1010 (230 bước) và Atlanta 1012 (72 bước) qua các chốt để gọi luật chọn preflush. Nền đã thông gió cả 302 bước, không còn cơ hội bật thêm. Trong 274 bước đủ tin cậy còn ít nhất 30 phút, có 118 bước dự báo giảm ít nhất 0,2 K. Phòng nóng nhất luôn vượt biên trên ít nhất 0,354 K trong 274 bước, nên H không cho trì hoãn. Không thể ước lượng tác động của một lần đổi lệnh thực sự.

Trên v23c, 06–10h chiếm 35,99% tổng điểm và 79,68% phạt tiện nghi. Tổng trung bình mỗi lượt trong khung này là 10,568525 và 0,659342. Các cửa sổ cố định 06–12h và 12–18h dùng để theo dõi phục hồi lần lượt có tổng điểm 14,168927 và 8,511210, phạt tiện nghi 0,738375 và 0,066678. Mọi Δ bằng 0. Các khung có giao nhau, không cộng lại. Tỷ trọng buổi sáng không chứng minh nguyên nhân từ OAT.

## Dự báo nhân quả

Mỗi 5 phút chấm dự báo đã phát trước khi thêm mẫu mới. Persistence giữ nguyên OAT. Xu hướng lấy độ dốc trung bình sáu bước gần nhất, nhân 0,9 sau mỗi bước dự báo. Thiếu lịch sử hoặc nhảy trên 0,6 K/bước thì giữ nguyên OAT, mất mẫu thì xóa lịch sử. H cần 24 sai số 30 phút gần nhất có MAE dưới 0,55 K và dưới 95% MAE persistence. Khi còn ít nhất 30 phút, nếu dự báo tăng từ 0,2 K thì cho phép bật sớm khi phòng cách biên trên tối đa 1,25 K. Nếu giảm từ 0,2 K thì chỉ trì hoãn khi mọi phòng dưới biên.

Đơn vị K, bias bằng dự báo trừ quan sát. Gần là lúc phát dự báo còn trên 0 đến 3,5 giờ trước giờ bắt đầu theo lịch v23c. Chỉ tính log nền, hai seed có thể cùng chuỗi thời tiết.

| Khung | Phút | Mẫu | MAE giữ nguyên | MAE xu hướng | Bias giữ nguyên | Bias xu hướng |
|---|---:|---:|---:|---:|---:|---:|
| Cả lượt | 15 | 40260 | 0,245 | 0,127 | 0,004 | 0,001 |
| Cả lượt | 30 | 40200 | 0,479 | 0,309 | 0,008 | 0,003 |
| Cả lượt | 60 | 40080 | 0,922 | 0,708 | 0,017 | 0,010 |
| Gần | 15 | 4200 | 0,170 | 0,095 | 0,033 | −0,019 |
| Gần | 30 | 4200 | 0,325 | 0,243 | 0,039 | −0,051 |
| Gần | 60 | 4200 | 0,629 | 0,593 | −0,008 | −0,146 |

[Bảng đầy đủ theo sáu khí hậu và khung giờ](v23c_oat_forecast.csv). Ở chân trời 60 phút gần khởi động, MAE xấu đi ở Fairbanks (0,818 → 0,867), Denver (0,605 → 0,611) và Singapore (0,267 → 0,270). Sai lệch âm lớn nhất tại Denver (−0,470 K).

## Tệp kết quả

Trong worktree, run_oat/results/v23c_oat.zip chứa cases.csv, summary.json, lock.json và các cặp JSON, CSV nén từng lượt. SHA-256 của ZIP là aa9d001efc8b4349e91e0ab960de6bcb859e16b5a2fff6352d4538842d9bfc97. Gắn ZIP vào RESUME để tiếp tục với cùng mã. Chạy lại kiểm tra bằng lệnh sau từ gốc worktree.

```powershell
python research/energy/v23c_oat/analyze.py run_oat/results
```
