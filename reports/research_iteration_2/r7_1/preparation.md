# R7.1 — Chuẩn bị kiểm tra zero residual

Wrapper nhận action liên tục từ controller nền rồi cộng residual tối đa ±0,10 trên thang chuẩn hóa, sau đó kẹp theo bounds thật. Action rời rạc giữ nguyên. Mỗi episode khởi tạo controller mới. Trạng thái kết thúc, trạng thái cắt episode, observation và reward được truyền lại từ env.

Bốn test với backend kiểm chứng nhỏ đã đạt. Chúng bao phủ action giống hệt khi residual bằng 0, reward và cả hai trạng thái kết thúc, reset tái lập action hash, clipping và từ chối NaN.

Lệnh kiểm định đủ horizon đã có. Nó khởi tạo một controller nền độc lập để đối chiếu từng action từ cùng quan sát, rồi so trace có checksum đã lưu của evaluator với trace còn lại theo timestamp, reward, occupancy và nhiệt độ từng zone. Đặt tolerance tuyệt đối 1e-7. Quyết định PASS đòi hỏi đúng hai kịch bản 8.640 bước có topology khác nhau và cùng config của controller đã khóa. Hai lượt thật còn chờ kết quả R2.6.

- [Wrapper](../../../research/rl/residual_env.py)
- [Lệnh kiểm định](../../../research/rl/validate_residual_wrapper.py)

## Điều phối từ evidence R2.5/R2.6

Lệnh `continue_iteration2_residual.py` xác minh đủ ma trận R2.5 và khóa controller R2.6. Trong số trace hợp lệ của controller đó, nó chọn topology nhỏ nhất với dải thời tiết ấm nhất sẵn có và topology lớn nhất với dải lạnh nhất sẵn có. Khi trùng hạng dùng thứ tự ID ổn định. Lựa chọn và checksum các trace được ghi trước khi chạy lại. Chỉ trạng thái sai khác đã đo ở action, timestamp, trajectory hoặc reward tạo kết luận STOP. Lỗi đầu vào hay lỗi tiến trình giữ trạng thái cần xử lý.

PPO kiểm đủ hai ca, hai topology, hash action và sai lệch tối đa 1e-7 cho cả trajectory lẫn reward tổng. Bộ 15 test R7 đạt, trong đó có kiểm lựa chọn hai ca. Chưa có hai lượt simulator R7.1 vì R2.6 chưa khóa.
