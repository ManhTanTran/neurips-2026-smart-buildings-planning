# v23c_lead · Thời điểm làm lạnh trước giờ làm

**Quyết định ngày 14/12/2026 · Sửa trước khi cân nhắc thay v23c.** Trên train T6, chạy sớm hơn giảm điểm 0,0461% nhưng khoảng bootstrap chứa 0. Điện trước ca tăng 47,39%, phạt tiện nghi tăng nhẹ và một tòa xấu đi ở cả hai seed. Chưa có dev_14. Giữ v23c làm đối chứng. Mốc public 0,00936 của g01-02 do chủ dự án báo trong [T6](t6.md). Không suy ra mức cải thiện public.

## Kết quả Kaggle CPU

[Notebook riêng tư](https://www.kaggle.com/code/tung12122006/v23c-lead-cpu) đã hoàn tất. Bản gửi đặt MPLBACKEND=Agg, bật log tức thì, chạy sàng và tự xác nhận khi có khóa. Mã nhúng trùng bản bàn giao, SHA-256 `6d7135694150479c582306dcedf7c39e13af432e41edb6b512c7214e3c202452`. Đã kiểm CRC ZIP, SHA CSV, tham số, khóa sàng, từng cặp và tính lại điểm từ 88.704 dòng của 44 lượt riêng biệt. Tổng thời gian ghi nhận 4,82 giờ. Không chạy lại các lượt sàng hợp lệ.

Trên 4 ca sàng, cả hai biến thể đạt 0,014788866 so với 0,014801462 của v23c, giảm 0,0851%, thắng 3 và hòa 1. SHA hành động trùng nhau giữa hai biến thể. Không có bước nào rút ngắn lead ở `both`. Theo thứ tự khi hòa, khóa `early`. Chưa có bằng chứng về tác dụng của khởi động muộn.

| Trung bình 20 lượt train | v23c | early | Δ |
|---|---:|---:|---:|
| Điểm toàn kỳ | 0,0145642243 | 0,0145575117 | −0,0000067127 |
| Năng lượng | 0,0062493487 | 0,0062439516 | −0,0000053971 |
| Carbon | 0,0079043953 | 0,0079025515 | −0,0000018438 |
| Tiện nghi | 0,0004104803 | 0,0004110086 | +0,0000005282 |
| Điện trước ca (kWh/7 ngày) | 141,22 | 208,15 | +66,93 |
| Tổng phạt hai giờ đầu/7 ngày | 0,452913 | 0,453651 | +0,000738 |
| Buổi sáng đúng cận trên | 73/100 | 92/100 | +19 điểm % |
| Thời gian cả lượt (giây) | 398,15 | 390,70 | −7,44 |

Thắng 7, hòa 10, thua 3 lượt. Tính theo tòa, thắng 4, hòa 5, thua 1. Δ theo seed 73001 là −0,04354% và 73002 là −0,04861%. Bỏ bốn lượt đã dùng để chọn còn −0,03614%, vẫn có tòa trùng tập sàng. Bỏ tòa tốt nhất 1010 còn Δ −0,0000025134. Khoảng bootstrap 95% theo tòa [−0,000019449, +0,000004927]. Trọng số mùa đông 40% tính lại theo v23c cho 0,0145642243 → 0,0145523473 (−0,08155%). Thời gian đo gồm simulator, không đủ để kết luận policy chạy nhanh hơn.

| Tòa và thời tiết | Δ % seed 73001 | Δ % seed 73002 | Đúng giờ v23c → early / 10 | Bước đổi lịch |
|---|---:|---:|---:|---:|
| 1010 phoenix_3 ★ | −0,4914 | −0,6602 | 10 → 10 | 154 |
| 1011 singapore_3 ★ | −0,1012 | −0,0970 | 0 → 7 | 60 |
| 1012 atlanta_3 ★ | −0,0300 | +0,0003 | 9 → 9 | 12 |
| 1015 minneapolis_2 ★ | 0 | 0 | 10 → 10 | 0 |
| 1007 denver_3 | 0 | 0 | 8 → 8 | 0 |
| 1014 fairbanks_1 | 0 | 0 | 10 → 10 | 0 |
| 1021 fairbanks_2 | 0 | 0 | 10 → 10 | 0 |
| 1008 fairbanks_2 | 0 | 0 | 10 → 10 | 0 |
| 1017 phoenix_4 | −0,3697 | −0,3170 | 0 → 8 | 221 |
| 1005 singapore_1 | +0,4519 | +0,4108 | 6 → 10 | 222 |

★ Chỉ seed 73001 dùng khi sàng. Ca xấu nhất 1005/73001 tăng 0,000028984 điểm. Ở cùng tòa, điện trước ca trung bình tăng 123,14 kWh/tuần dù tỷ lệ đúng giờ cải thiện. Cả hai seed có lần đầu đổi lệnh lúc 03:05, tốc độ 0,41 và 0,38 K/giờ, trễ 10 phút, dự báo 321 và 357 phút, lead từ 30 lên trần 179,69 phút. Phoenix cũng chạm trần và lại có lợi. Cần thử giới hạn phần kéo sớm khi dự báo vượt xa trần và đo lại chi phí toàn kỳ trước khi quyết định.

**Kiểm tra cơ chế.** Cả 669 bước đổi lịch đều có lệnh lạnh và SHA lệnh khác v23c cùng bước. Sau lần khác đầu tiên, trạng thái hai nhánh có thể đã phân kỳ. Ở cả 10 lượt có thay đổi, lần đầu khác lệnh đều trùng lúc đổi lịch. Riêng Atlanta 73001 lúc 04:45 ngày 21/04/2023, v23c đang preflush, early tăng lead từ 30 lên 75,29 phút và phát lệnh khác. Năm tòa còn lại có SHA toàn lượt giống nền.

**Chi phí cả ngày.** Trên v23c, 06–10h chiếm 35,99% điểm và 79,68% phạt tiện nghi. Đóng góp 06–10h giảm 0,0000785762 điểm nhưng phần trước giờ làm tăng 0,0000989328. Các giờ còn lại giảm khoảng 0,0000270692. Riêng phạt tiện nghi 06–10h tăng 0,16%. Đạt cận trên đúng một thời điểm chưa bảo đảm giảm phạt trong suốt ca.

Kiểm tra lại bằng `python -m research.energy.v23c_lead.audit.check` từ gốc worktree. ZIP gốc (⟨v23c_lead.zip⟩) có SHA-256 `914bd684a3701998c984e2a01b685f6e4c4050bc3b1fa3bb83632ceb6af1ca4b`. CSV 20 cặp (⟨v23c_lead_pairs.csv⟩) và log (⟨v23c-lead-cpu.log⟩) lưu cục bộ trong thư mục experiments được Git bỏ qua.

## Đối chứng và can thiệp

Nhánh `research/v23c_lead` dựa trên `666e739`. [Báo cáo T6](t6.json) xác nhận g01-02, 20 lượt và điểm train có trọng số 0,0145785855. Checkout không có biên nhận từng lượt kèm tám giá trị. [Mã policy](../../research/energy/v23c_lead/policy.py) dùng đúng tám số từ đề bài, tạo lớp con bằng `type` như `tune_v16.run_one`, in và assert trên từng instance. Chế độ `v23c` tắt can thiệp, vẫn thu chẩn đoán. Không sửa registry hoặc policy nền.

V20 kế thừa V6. Khi gọi `_targets`, PreflushControl gọi V2 qua chuỗi RulePreflush, V3 và CmaConstants. V2 gọi lịch rồi cập nhật chốt áp suất. Lớp CoolingSchedule chen ngay trước HbdSchedule, gọi lịch gốc một lần. Preflush nhận cờ kích hoạt sau khi lịch trả về. Dispatch có thể tắt AHU dù lịch bật. Vì vậy cần xem cả `changed`, `flush`, `cold_command`, `command_start` và SHA lệnh theo bước.

* Lệnh ở k−2 được ghép với biến thiên cảm biến ở k như HbdObserver. Chỉ lấy phòng nóng trên cận, không có nhiệt cấp lại, tải lạnh ước tính trên 5 W/m² và loại AHU đang preflush. Đây là tải suy từ lệnh. Trung vị giảm nhiệt khi AHU nghỉ trong 12 mẫu gần nhất bù phần hạ tự nhiên dương. Ước lượng này có thể lệch khi thời tiết đổi.
* Loại mức giảm không vượt 0,015 K hoặc nửa mức nhiễu, và mức vượt 1 K/bước. Tốc độ là trung vị 48 mẫu hợp lệ gần nhất. Độ trễ tính tới lần giảm rõ đầu tiên mỗi chuỗi tải liên tục, trung vị 12 chuỗi. Cần ít nhất 4 mẫu cùng một phép đo trễ. Trọng số tăng theo số mẫu và số chuỗi, giảm theo độ lệch tuyệt đối trung vị, tối đa 0,8. Chưa đủ mẫu hoặc tốc độ bằng 0 thì dùng lịch gốc.
* Dự báo bằng khoảng vượt cận trên đã trừ biên chia tốc độ, cộng trễ. Trộn với lead gốc đã nhân `lead_scale` đúng một lần. Giới hạn 30 đến khoảng 179,69 phút. `early` chỉ kéo sớm, `both` cho cả hai hướng. Nếu đang cần sưởi hoặc dự báo bước trôi tự do xuống dưới cận thấp, giữ nguyên lịch. Khi kéo sớm chỉ thay cận cao theo công thức dốc gốc. Nếu lead nền thường chạm 30 phút thì gần như không có dư địa rút ngắn.

## Chạy và tiếp tục

Tại thư mục gốc dùng Python 3.11+ có NumPy, SciPy, PyYAML để kiểm thử và đóng gói lại.

```powershell
python -m unittest research.energy.v23c_lead.test_v23c_lead
python -m research.energy.v23c_lead.build
```

Nhập [notebook](../../notebooks/v23c_lead.ipynb) vào Kaggle CPU, bật Internet. Notebook nhúng mã nguồn, giấy phép nền, manifest, bộ đo trích từ `breakdown.run` và test. Tải starter kit commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`, dùng uv với Python 3.12.13 và lockfile frozen. Kiểm tra SHA thời tiết và YAML tòa có xét CRLF/LF. Kiểm tra hash kịch bản theo generate_t6 trước khi chấm.

1. Chạy toàn bộ với `STAGE="smoke"`. 48 bước riêng mỗi chế độ chỉ để kiểm tra kết nối.
2. Đặt `STAGE="screen"`. Chạy v23c trước trên 1010/phoenix_3, 1011/singapore_3, 1012/atlanta_3 và 1015/minneapolis_2, seed 73001, đủ 2.016 bước. Sau đó chấm early và both. Chọn Δ điểm trung bình nhỏ nhất, hòa thì chọn Δ ca xấu nhất nhỏ hơn. Đây là khóa để kiểm tra, kể cả khi cả hai xấu đi. Nếu tất cả SHA lệnh đều trùng nền, dừng trước khi khóa và kiểm tra đường gọi.
3. Đặt `STAGE="confirm"`. Dùng lại các lượt khớp, chạy đủ 10 ca train T6 gồm 1014/fairbanks_1 với 73001 và 73002. Bốn lượt đã chọn có `selected=true`. Đây vẫn là train.
4. Nếu đủ tài nguyên đặt `STAGE="dev"`, trỏ `DEV_ROOT` tới thư mục có `configs/research_iteration_2/splits-v2.yaml` và `experiments/research-iteration-2/scenario-preflight-v1` gồm biên nhận D2–D4 và scenarios như validate_recovery. Chấm riêng 14 ca × 8.640 bước, seed 71004.

`LIMIT` giới hạn số lượt mới mỗi lô, 0 chạy hết. Tải `/kaggle/working/v23c_lead.zip` sau mỗi lô. Phiên mới đặt `RESUME` là đường dẫn ZIP cũ trước khi chạy toàn bộ. Kiểm tra mã phiên bản, SHA CSV và khóa sàng. Lượt dở chạy lại nguyên ca. Không gộp smoke. Không cần nộp bài.

## Cách đọc

Mỗi thư mục chế độ/tòa/thời tiết/seed-bước có `steps.csv` và `receipt.json`. Xem dự báo, lead cũ/mới theo phút, thời điểm phát lệnh sau dispatch, kWh quạt + lạnh + bơm trong cửa sổ 3,5 giờ trước ca, tổng phạt tiện nghi hai giờ đầu và đóng góp điểm 06–10h chia tổng bước. `on_time` là tỷ lệ lần chuyển vào giờ làm có toàn bộ cảm biến không vượt cận trên, bỏ lần thiếu bước trước. Cảm biến có trễ. Điện và phạt lấy từ bộ đo ngoài policy.

JSON từng giai đoạn ghép đúng case, seed, steps, initial_sha và occupancy_sha. Mỗi lượt dùng trị tuyệt đối trung bình reward toàn kỳ. Δ bằng ứng viên trừ v23c, % chia điểm v23c. Tách energy, carbon, comfort và thời gian. Báo lượt thắng, tòa thắng, ca xấu nhất, bỏ tòa tốt nhất và bootstrap ghép theo tòa 10.000 lần khi đủ 8 tòa. Mục `t6` riêng chuẩn hóa mùa đông 40% theo v23c. Muốn đối chiếu đúng trọng số lịch sử, đặt `V20_RECEIPTS` tới mảng JSON 20 biên nhận v20 có năm khóa ghép và score. Không so trực tiếp số chuẩn hóa lại với 0,0145785855.

Kiểm tra trên máy local gồm chín test dữ liệu giả, đối chiếu 96 bước tắt can thiệp với V20 đã áp tám tham số, trường hợp đổi lệnh sau preflush, reset, tốc độ, sưởi, cuối tuần, ghép cặp, CSV và resume. Đã kiểm tra cấu trúc notebook và khởi tạo môi trường sạch.
