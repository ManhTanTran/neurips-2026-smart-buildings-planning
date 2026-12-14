# Heat-Balance Dispatch

> **Không công khai kho mã trước khi làm rõ quyền phân phối.** Giấy phép notebook của une-vie-à-viber **CHƯA XÁC MINH**. Giấy phép Apache 2.0 của mã HBD gốc từ nmindui không xác lập quyền đối với phần này.

Bản sao nguyên văn của ô policy trong notebook **SmartBuildingbynmindui**, phiên bản 2, tác giả **nmindui**. Điểm công khai Kaggle **0.00953**. Tệp `policy.py` giữ nguyên byte của bản sao nội bộ. [Notebook nguồn](https://www.kaggle.com/code/nmindui/smartbuildingbynmindui) · [Bản sao nội bộ](../../../research/energy/external/heat_balance_dispatch.py) · [Giấy phép Apache-2.0](LICENSE)

## Nguồn tham khảo

Ý tưởng đổi hai bộ tham số theo thời tiết của v23d tham khảo notebook của une-vie-à-viber. **Các hằng số của v23d do nhóm dò.** T10 từng chấm hai bộ `MILD` và `COLD` của tác giả này làm mốc. Nhóm ấm của T10 khởi động từ `MILD`. v23d dùng bộ ấm v23c của T6 và bộ lạnh do T10 dò, không dùng bộ ấm của T10.

[Danh mục và SHA-256](../../../kaggle_submission/README.md) · [Nguồn từng bản và phép kiểm chứng](../../../reports/refactor/dot1.md).
