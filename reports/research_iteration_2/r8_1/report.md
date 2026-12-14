# R8.1 — Khóa bộ kiểm định cuối D5

**PASS cho phạm vi tòa nhà và đoạn thời tiết chưa thấy.** Đã sinh và khóa 30 cặp từ sáu seed tòa nhà × năm đoạn thời tiết. Mỗi cặp dự kiến chấm đủ 8.640 bước. Đã kiểm không trùng seed, không trùng ID đoạn và không chồng lấn khoảng 30 ngày trên cùng nguồn thời tiết với lịch sử hoặc D2–D4.

Năm đoạn thuộc bốn trạm starter kit đã biết, trong đó hai đoạn Minneapolis cách nhau và không chồng lấn. Kết luận D5 về sau giới hạn ở tòa nhà mới và đoạn thời tiết chưa thấy. Dữ liệu sinh từ nguồn starter kit đã ghim, không thêm thời tiết bên ngoài.

Manifest khóa SHA-256 của split, nguồn thời tiết, geometry, 90 file config/floor plan/zone map và license starter kit. Hai test đạt cho chống trùng và từ chối sửa manifest. Hai lần chạy độc lập tái lập cùng hash `eb3777f2fcc7cae0f1ae54a9d285c39ea2e4e9f533463ff559ae18d29fcac3bf`.

Đây là khóa dữ liệu, thực hiện trước kết quả chọn controller. Chưa chạy bất kỳ rollout D5 nào. Sau khi có finalist qua D4, R8.2 sẽ tạo manifest chạy tham chiếu checksum này cùng hash controller và môi trường.

- [Manifest D5](../../../configs/research_iteration_2/d5-final.yaml)
- [Checksum D5](../../../configs/research_iteration_2/d5-final.sha256)
