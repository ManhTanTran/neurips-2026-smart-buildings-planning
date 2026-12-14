# T14 · Residual RL cho v23c

**Trạng thái** — Đề xuất thí nghiệm, chưa huấn luyện. Đầu ra đầu tiên là notebook K1 đo xem thay đổi biên tiện nghi có đủ tác động để đáng huấn luyện PPO hay không. Mọi ngưỡng dưới đây là lựa chọn thiết kế ban đầu, cần chốt trước khi xem kết quả tương ứng.

## 1. Câu hỏi và đối chứng

Liệu việc học cách chỉnh riêng biên sưởi và làm mát theo trạng thái tòa nhà có giảm ít nhất 2% điểm trung bình trên tòa chưa thấy so với v23c, đồng thời vượt cách chỉnh biên cố định tốt nhất trên dev?

- Nền duy nhất là [v23c g01-02](../../kaggle_submission/v23c_t6_g01_02.ipynb), SHA-256 **e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e**. Dùng cách trích cell của research/t12/build.py trên track/t12. Giữ giấy phép và kiểm tra hash trước mỗi lần đóng gói. Không sửa notebook gốc.
- 20 cặp T6 (ngoài kho, `paper_review/v23c.csv`) cho thấy v23c thắng v20 trên cả 20 lượt train. Ở 1015/Minneapolis, phạt tiện nghi ăn mất 95,4–97,9% phần tiết kiệm năng lượng và carbon. Chưa biết do lạnh, nóng, khởi động muộn hay một vài phòng. Xem phân tích gốc (ngoài kho, `paper_review/GAP.md`). Chênh lệch buổi sáng của v23a so với v6 chỉ là gợi ý.
- Điểm public ghi trong dự án là 0,00936 cho v23c và 0,00931 cho v23a. Giảm 2% từ v23c tương đương 0,0091728 nếu cùng tập đánh giá. Đây là phép quy đổi, không dự báo điểm public. Nếu có v23a, chạy thêm như mốc tham khảo trên cùng ca.
- Chạy simulator trong notebook Kaggle CPU theo cách làm T12/T13. Local chỉ kiểm thử giả lập, đóng gói và phân tích log. Đối chiếu [mô tả cuộc thi](https://smart-buildings-2026.github.io/competition/competition.html) và evaluator thực tế trước khi khóa manifest.

## 2. Thiết kế controller

### Điểm can thiệp

Trong notebook, cell 2 (đếm từ 0) tính estimate sau khi xử lý trễ lệnh, rồi gọi _targets trước _dispatch. Cell 3 xử lý áp suất, cell 5–7 xử lý preflush, cell 8 đặt tham số v23c. Chèn một hook trong _targets gốc **ngay sau khi sao chép comfort_low, comfort_high ở nhánh now có hoạt động, trước khi áp dụng released**. Builder phải khớp đúng một vị trí và thất bại nếu nguồn đổi.

1. Giữ công thức gốc theo phòng i là mᵢ = clip(0,0203605 + 2,3250935 × noiseᵢ, BASE_MARGIN, 0,50) K. Trong mã lấy hằng số chính xác từ instance.
2. Actor trả hai số chung cho tòa nhà u_heat, u_cool trong [−1, 1]. Tính m_hᵢ và m_cᵢ bằng clip(mᵢ + 0,10 × u, BASE_MARGIN, MAX_MARGIN). Đặt lowᵢ = Tmin + m_hᵢ và highᵢ = Tmax − m_cᵢ. Dấu dương siết biên. Log cả yêu cầu và mức thay đổi thực sau clip.
3. Nếu action bằng 0, trả nguyên mảng gốc. Nếu thiếu dữ liệu bắt buộc, gặp NaN, sai shape, low ≥ high hoặc lỗi inference, dùng nguyên cặp gốc và ghi lý do. Không gọi _targets hai lần vì có cập nhật lead_scale và bộ đếm. Để đường dispatch gốc lưu đúng lệnh thực thi cho bước sau.
4. Không tác động ngoài giờ, khi nhánh empty trả về hoặc với phòng đã được v23c thả điều khiển. Giữ nguyên preflush, ước lượng tải, trọng số chi phí, logic áp suất, lead_scale và các giới hạn thiết bị. Tác động gián tiếp qua nhiệt độ và phản hồi vẫn được tính.
5. Quyết định mỗi 3 bước 5 phút. Giữ action, tính lại biên từ noise hiện thời mỗi bước. Xóa action khi rời nhánh hợp lệ, lấy quyết định mới khi quay lại. Khi reset, xóa lịch sử, đồng hồ và hidden state nếu có.

### Đầu vào actor và critic

| Nhóm | Biến quan sát tại thời điểm ra quyết định |
|---|---|
| Thời gian | sin/cos giờ, ngày trong tuần, thời gian từ đầu lịch hoạt động |
| Tiện nghi | Với mỗi phía, lấy trung bình, p90, max và tỷ lệ dương của Tmin − estimate hoặc estimate − Tmax |
| Động học | Trung bình và p90 của thay đổi nhiệt 15 phút, noise và trị tuyệt đối estimate − reading |
| Bối cảnh | Nhiệt độ ngoài trời trung bình theo zone_ahu, cờ có người từ count_col, lead_scale, tỷ lệ phòng ở trần biên, cặp hiệu chỉnh sưởi và lạnh ở quyết định trước |
| Dữ liệu thiếu | Cờ thiếu cho biến tùy chọn, giá trị thay thế cố định sau chuẩn hóa, cờ chưa đủ lịch sử |

Gộp theo phòng để kích thước bất biến khi đổi tòa. Chỉ dùng quan sát và bộ nhớ policy đến bước t. Không đưa ID tòa, seed, lịch người thật trong tương lai, trạng thái ẩn simulator hoặc điểm chấm vào actor hay critic. Fit chuẩn hóa trên train, cố định khi đánh giá và xuất bản. Kiểm thử hoán vị phòng đồng thời với ánh xạ AHU.

## 3. Chia dữ liệu trước khi chạy

| Tập | Ca đề xuất | Mục đích |
|---|---|---|
| Train | T6 1005, 1007, 1008, 1010, 1012, 1015 theo đúng weather trong CSV | Đo cơ chế, thu rollout và fit policy |
| Dev | T6 1011, 1014, 1017, 1021 | Chọn biên cố định, checkpoint và kiến trúc. 1014/Fairbanks là ca cần giữ lợi ích |
| Test khóa | Sinh riêng ít nhất 6 hình học mới × 5 trạm thời tiết × 3 seed môi trường × 30 ngày | Xác nhận cuối cùng trên 90 lượt mỗi policy |

Dev T6 từng tham gia nghiên cứu v23c nên không được gọi là test độc lập. Đối chiếu hash hình học với các manifest đã dùng, chia theo tòa trước khi nhân thời tiết. Kiểm tra từng cặp tòa và trạm có thể chạy, khóa danh sách, hash, phiên bản simulator, thời lượng, seed và trọng số trước khi xem điểm. Nếu không tạo được tập mới thì chỉ báo cáo kết quả dev.

Dùng 73001 và 73002 để tái lập T6, seed rollout train riêng từ 74000, dev 75001–75002, test 76001–76003. Seed khởi tạo mạng 11, 23, 47 độc lập với seed môi trường. Ghép cặp theo hình học, thời tiết, seed, thời điểm bắt đầu và trạng thái đầu. Xác nhận cùng ngoại sinh, không buộc trạng thái nhiệt sau hành động phải giống nhau.

## 4. Lộ trình và điều kiện chuyển bước

### K0 · Khóa baseline và đo chi phí

- Tạo research/t14/{build,adapter,features,metrics}.py, tests/hvac/test_t14.py và notebooks/t14_k1.ipynb. Tách code train khỏi code inference. Ghi log và tiêu đề cell tiếng Việt UTF-8.
- Chạy v23c gốc và wrapper action 0 trên 1015, 1010 và 1014, mỗi ca 2 ngày cùng seed. So sánh từng lệnh, trạng thái bộ nhớ, thời điểm bật preflush, số bước và từng thành phần điểm. Yêu cầu lệnh giống hệt và sai lệch điểm tuyệt đối ≤ 1e−10 khi chạy xác định. Nếu lệch, tìm bước đầu tiên và kiểm tra RNG, kể cả đối lưu Numba như T9.
- Đo thời gian khởi tạo, bước/giây sau khởi động, RAM đỉnh, thời gian ghi checkpoint với 1 và 2 worker. Dự toán giờ = tổng bước simulator / thông lượng gộp / 3600 + thời gian khởi tạo, đánh giá và cập nhật mạng. Dự phòng 25%. Chia job theo ngân sách thực đo. Chỉ chuyển K1 khi parity đạt.

### K1 · Đo tác động của biên trước khi học

1. Trên 1015/Minneapolis, 1010/Phoenix và 1012/Atlanta, chạy 2 seed T6 × 7 ngày liên tiếp × 5 cấu hình gồm gốc và từng trục ±0,10 K riêng lẻ. Tổng 60.480 bước nếu mỗi ngày có 288 bước. Kéo dài khi không có đủ ngày hoạt động.
2. Tách phạt nóng/lạnh theo phòng và giờ nếu evaluator cho phép. Nếu chỉ đo được độ lệch nhiệt, ghi rõ đó là chỉ báo. Ghi tỷ lệ clip, tỷ lệ lệnh thiết bị thực sự đổi, tải sưởi/lạnh, phạt tiện nghi, năng lượng, carbon và tổng điểm cả ngày. Kiểm tra riêng 2 giờ đầu lịch hoạt động.
3. So với gốc, tìm các trạng thái mà dấu hiệu chỉnh tốt đổi theo khí hậu hoặc thời điểm. Nếu có fork, thử các nhánh cùng checkpoint tại 24 thời điểm phân tầng theo nóng/lạnh và đầu/giữa ngày. Giữ hiệu chỉnh 15 phút, trả về gốc và đo thêm 3 giờ. Chỉ so khi nhánh 0 tái lập được rollout gốc. Không cộng các cửa sổ chồng nhau thành mức cải thiện cả ngày.
4. **Đi tiếp** nếu ít nhất một cấu hình giảm ≥0,5% điểm trên một ca ở cả hai seed và có bằng chứng lựa chọn tốt thay đổi theo trạng thái. Nếu một cấu hình vượt trội đồng đều, ưu tiên kiểm tra luật cố định trên dev. Nếu lệnh ít thay đổi (<5% bước hợp lệ) hoặc lỗi chủ yếu phát sinh trước giờ hoạt động, chuyển sang nhánh lead ở mục 7. Đây là phép sàng lọc, không phải cận trên của RL.

### K2 · Đối chứng đơn giản và Residual PPO

- B0 là v23c. B1 chọn một cặp cố định từ lưới {−0,10, 0, +0,10}² K trên dev. B2 là luật theo trạng thái, tăng biên tương ứng 0,10 K nếu có phòng dự báo vượt phía đó, còn lại giữ gốc. Cả ba dùng cùng lịch đánh giá. Không chọn riêng theo ID.
- P1 là PPO với actor và critic MLP riêng, mỗi mạng 2 lớp 64 nút tanh. Gaussian chéo, log_std ban đầu −1,5, mean khởi tạo 0, tanh trước khi áp biên. Lưu mẫu trước tanh và tính log-prob nhất quán. Khi đánh giá dùng tanh(mean). Khởi tạo xác định phải khớp B0.
- Reward từng bước là âm chi phí gốc lấy từ evaluator, giữ dấu và trọng số sau khi kiểm tra với tổng điểm B0. Chia cho một hằng dương cố định từ train để ổn định số học. Không trừ điểm của một trajectory khác ở từng bước. Không thêm phạt phụ trong P1.
- Gom từ quyết định đến ngay trước quyết định kế tiếp, kể cả các bước đêm do v23c tự chạy. Với k bước, dùng tổng reward chiết khấu theo γ₅ = 0,995 và bootstrap γ₅^k. GAE dùng λ = 0,95 mỗi quyết định. Phân biệt kết thúc thật với cắt rollout, giữ trạng thái qua nửa đêm. Các bước trước quyết định đầu vẫn tính vào điểm báo cáo. Không tạo action giả cho thời gian tắt.
- Khởi điểm Adam 3e−4, clip 0,2, 4 epoch, minibatch 64, 512 quyết định hợp lệ mỗi lần cập nhật, hệ số value 0,5, entropy 0, max grad norm 0,5. Theo dõi KL, clip fraction, value loss, độ lệch chuẩn action, tần suất bão hòa và fallback.
- Smoke test 2 update với seed 11. Pilot 8.192 quyết định, đánh giá sau mỗi 2.048 trên dev 7 ngày. Tính số bước thật bằng 3 × số quyết định / tỷ lệ thời gian hợp lệ, hiệu chỉnh bằng log K0. Nếu không vượt B0 trên dev, kiểm tra reward, action và gradient trước khi tăng ngân sách. Nếu có checkpoint thắng B0 trên dev, chạy tối đa 32.768 quyết định mỗi seed mạng, lặp 3 seed. Ghi rõ chi phí dev ngoài chi phí train.
- Chọn checkpoint theo điểm dev trung bình trên ca, ưu tiên bản đơn giản khi hòa. Chạy lại B0/B1/B2 và ứng viên trên dev đủ 30 ngày. Chỉ mở test nếu giảm ≥2% so B0, vượt cả B1/B2 và ít nhất 2/3 seed mạng thắng B0. Chọn một mô hình bằng quy tắc đã khóa trên dev, không chọn theo test.

### K3 · Kiểm tra tổng quát hóa khi P1 có tín hiệu

| Nhánh | Thay đổi duy nhất | Câu hỏi |
|---|---|---|
| P2 | P1 + lấy mẫu cân bằng tòa, thời tiết, ngày bắt đầu và seed trong train | Lợi ích có bền khi phân phối thay đổi? |
| P3 | P1 + GRU 32 nút thay lớp ẩn thứ hai, chuỗi 32 quyết định, giữ hidden giữa các đoạn cùng episode | Lịch sử có thêm thông tin ngoài observer v23c? |
| P4 | Kết hợp P2 và P3 chỉ khi từng nhánh có ích | Lợi ích có cộng thêm? |

Mở K3 khi P1 thắng B0 trên dev 7 ngày ở ít nhất hai lần đánh giá nhưng lợi ích khác nhau nhiều giữa các tòa. Nếu P1 đã đạt điều kiện mở test trên dev 30 ngày, có thể bỏ qua K3. Mọi ứng viên K3 phải qua cùng điều kiện mở test như P1. P1 dùng vòng lặp ca train cố định. Giữ cùng số quyết định và ngân sách đánh giá giữa các nhánh. Với GRU, đưa cả thời gian từ lần quyết định trước vào mọi đối chứng liên quan. Nếu generator hỗ trợ thay đổi vật lý, thử riêng phân phối tham số có ràng buộc và kiểm tra tính hợp lệ. Lấy mẫu scenario đơn thuần chưa tái hiện phương pháp của [NOMAD-RL](https://arxiv.org/abs/2609.05822).

### K4 · Đánh giá mù và đóng gói

Đóng băng mã, trọng số, chuẩn hóa, danh sách ca, seed và tiêu chí trước khi chạy. Chạy B0, đối chứng đơn giản tốt nhất và một ứng viên đã chọn. Với 90 lượt × 8.640 bước × 3 policy cần 2.332.800 bước, chưa tính chạy lại do lỗi. Có thể chia job và ghép bằng manifest. Không dùng kết quả từng phần để đổi policy.

- Tính S theo evaluator, lấy trị tuyệt đối trung bình reward từng ca nếu đúng quy tắc đã đối chiếu. Trung bình seed trong từng cặp tòa–trạm rồi lấy trung bình đều các cặp. G = 100 × (S_B0 − S_P) / S_B0. Không lấy trung bình phần trăm từng ca.
- Báo cáo Δ tuyệt đối theo thành phần, tỷ lệ thắng, ca xấu nhất, kết quả bỏ lần lượt từng tòa và khoảng 95% bootstrap ghép cặp theo tòa, 10.000 lần. Chỉ có 6 tòa nên khoảng này mang tính tham khảo. Nếu thiếu cặp, chạy bù trước khi kết luận.
- **Đề nghị đưa vào submission** khi G ≥ 2%, vượt đối chứng đơn giản, cận dưới khoảng bootstrap > 0, không tòa nào xấu hơn 3% sau trung bình thời tiết và seed, phạt tiện nghi trung bình không tăng quá 5% so B0 và không có lỗi inference. Nếu phạt nền bằng 0, yêu cầu giữ bằng 0. Nếu không đạt, lưu kết quả âm và giữ B0. Thử nghiệm mới sau khi xem test cần tập khóa mới.
- Xuất trọng số và chuẩn hóa sang NumPy, không cần train hoặc tải mạng khi chấm. So đầu ra với mô hình train trên 1.000 trạng thái, sai số action tối đa 1e−5, kiểm tra lại một rollout hoàn chỉnh và p95 thời gian inference theo ngân sách evaluator. Giữ cơ chế trở về B0 khi dữ liệu lỗi. Không tự nộp Kaggle.

## 5. Kiểm thử và khả năng chạy tiếp

- Unit test với dữ liệu giả gồm 1 và nhiều AHU, phòng nóng/lạnh đồng thời, nhánh empty, released, preflush, thiếu cảm biến, reset, clip hai phía, nhánh 0 và lỗi mạng. Kiểm tra đổi dữ liệu tương lai không làm đổi action hiện tại.
- Test reward trên chuỗi ngắn tính tay với k = 1, 3 và qua đêm. Kiểm tra ratio PPO bằng 1 trước cập nhật, gradient hữu hạn và trọng số thay đổi sau smoke test.
- Lưu sau mỗi update gồm mạng, optimizer, scaler, RNG, seed, tiến độ episode và rollout dở. Nếu simulator không phục hồi chính xác, chạy lại từ đầu episode với chuỗi action đã lưu và kiểm tra hash trước khi nối. Không nối mù hai đoạn.
- Mỗi job ghi manifest.json, metrics.csv, decisions.parquet, diagnostics.csv và checkpoint riêng dưới experiments/t14/<run_id>/. Khóa duy nhất gồm policy, hash model, tòa, trạm, seed, thời điểm và bước. Ghi trạng thái hoàn tất sau khi kiểm tra số dòng và checksum.

## 6. Thứ tự bàn giao

| Mốc | Sản phẩm | Quyết định |
|---|---|---|
| K0–K1 | Notebook CPU, test parity, bảng chi phí và đồ thị theo giờ cho 3 ca train | Học biên, dùng luật cố định hoặc chuyển sang lead |
| K2 | Notebook huấn luyện, checkpoint, đường học theo bước thật và bảng B0/B1/B2/P1 | Có đáng mở rộng mạng hoặc dữ liệu? |
| K3 | Bảng so sánh cùng ngân sách và manifest mô hình đã chọn | Chốt một ứng viên |
| K4 | Báo cáo reports/tracks/t14.md, dữ liệu ghép cặp và notebook inference nếu đạt | Giữ v23c hoặc đề xuất ứng viên |

## 7. Nhánh dự phòng nếu lỗi nằm ở khởi động

Đổi **duy nhất** thời điểm bắt đầu điều hòa. Giữ nguyên hai biên. Tại lần đầu wait đi vào cửa sổ LEAD_MAX_HOURS trước lịch hoạt động, chọn một Δlead từ {−15, 0, +15, +30} phút và giữ đến khi bắt đầu lịch. Cộng sau phép nhân lead_scale, trước clip gốc. Không sửa lead_scale và không bỏ qua preflush. Đo chi phí từ lúc quyết định tới hết ngày, kể cả giờ vắng người. So bốn lựa chọn cố định với luật theo gap và tốc độ hồi nhiệt trước khi thử bandit. Nếu cả hai cơ chế đều không cho tín hiệu, dừng T14 thay vì tăng kích thước mạng.

