# Kết hợp điều khiển gió và nước trên v3 CMA

## Dữ liệu dùng để chọn hướng

Đối chứng Kaggle là v3 CMA 0.00944. Phép phân tích thiết bị bên dưới dùng năm tệp `experiments/energy/breakdown/*-HeatBalanceDispatchPolicy.npz` trên building_train_8, mỗi tệp 1.440 bước của **HBD nguyên bản**. Với bước thời gian cố định, tỷ trọng điện quạt tính bằng tổng fan_w chia tổng (fan_w + cooling_w + pump_w). Cột cuối đếm bước mà cả cooling_w và gas_w toàn tòa đều vượt 100 W. Ngưỡng chỉ dùng mô tả. Dữ liệu toàn tòa không ghép được một máy lạnh với coil cụ thể, và gas có thể dùng để nạp bình.

| Ca | Quạt trong điện ba thiết bị | Bước lạnh và gas đồng thời |
|---|---:|---:|
| Atlanta 1 | 93,6% | 2 |
| Denver 6 | 9,4% | 0 |
| Fairbanks 8 | 88,0% | 6 |
| Phoenix 4 | 5,3% | 0 |
| Singapore 7 | 6,0% | 0 |

Tỷ trọng này dùng để chọn ca pilot. Để ước tính dư địa về điểm, phải đo lại trên v3, quy đổi theo thành phần reward và tính cả chi phí gas. Ca Denver đã có pilot trực tiếp trên v3: B kích hoạt 81 bước và giảm 2,41% tổng điểm trên 864 bước, C kích hoạt 72 bước và giảm 2,13%. Phoenix không kích hoạt. Tòa pilot có trong dữ liệu huấn luyện checkpoint C. [Pilot v3](v6_preflush.md)

## 1. Bổ sung một điểm vận hành giữa hai nấc áp suất hoặc nhiệt độ gió

V3 đã tính chi phí quạt, máy lạnh, coil và phạt nhiệt độ để chọn một trong 9 áp suất × 10 nhiệt độ × 4 tỷ lệ hồi gió. Giả thuyết mới là khe giữa các nấc còn dư địa. Sau lượt tìm hiện tại, thử một điểm giữa mức thắng và mức áp suất liền dưới khi quạt chạy; tính lại van, coil và chi phí bằng cùng hàm. Thử riêng phương án điểm giữa nhiệt độ gió cấp, rồi mới xét cả hai. Giữ phương án cũ trong tập chọn và cho chốt Phoenix quyền tăng áp suất như hiện tại. Chỉ dùng quan sát và trạng thái nội bộ hợp lệ. [Lưới v3 kế thừa](../../hvac/policies/v1_modular/constants.py) · [Bộ điều phối](../../hvac/policies/v1_modular/dispatch.py)

EnergyPlus mô tả cách phối hợp lưu lượng và nhiệt độ gió để đáp ứng phòng cần lạnh nhất, với đánh đổi giữa điện quạt và điện lạnh/reheat. Modelica Buildings G36 cho ví dụ dùng yêu cầu từ phòng để chỉnh nhiệt độ cấp theo thời gian. Có thể dùng số phòng sát mép nóng, damper bão hòa và xu hướng nhiệt làm chốt cho thử nghiệm; các ngưỡng và chu kỳ của tòa thực cần kiểm tra lại trên simulator bước 5 phút. [EnergyPlus WarmestTemperatureFlow](https://bigladdersoftware.com/epx/docs/23-2/input-output-reference/group-setpoint-managers.html) · [Mã Modelica Buildings G36](https://github.com/lbl-srg/modelica-buildings/blob/v12.1.0/Buildings/Controls/OBC/ASHRAE/G36/AHUs/MultiZone/VAV/SetPoints/SupplyTemperature.mo)

**Thứ tự đo.** Trên trace v3 ở Atlanta và Fairbanks, đếm số lần ứng viên ở giữa thay đổi lệnh cuối sau chốt, giảm điện quạt ước tính và còn dư biên tiện nghi. Dùng Phoenix làm ca kiểm tra khi có phòng bão hòa. Nếu hứa hẹn, chạy vòng kín cùng seed, báo điện quạt, máy lạnh, gas, nhiệt độ sát biên, tổng điểm và thời gian suy luận. Điểm tối ưu theo mô hình có thể tốt hơn dù điểm simulator xấu đi; chỉ ra quyết định từ vòng kín.

## 2. Ghép preflush trước ca với điều khiển nước nóng theo tải coil

Hai can thiệp có thể bổ trợ hoặc triệt tiêu nhau. Gió mát trước ca có thể giảm điện lạnh nhưng khiến phòng biên cần sưởi trở lại khi mở cửa. Nếu nhánh coil qua pilot riêng, và B hoặc C có kết quả đáng giữ, chạy bốn nhánh cùng cửa sổ: A = v3, P = v3 + preflush đã chọn, W = v3 + coil, PW = cả hai. Ưu tiên B nếu bằng điểm và B rẻ hơn khi chạy. Khóa trước ca train và seed, chọn một ca có khả năng cả hai cùng hoạt động và một ca gần như không kích hoạt. Dùng thêm tòa ngoài tập huấn luyện C nếu chọn C.

Chỉ số tương tác I = điểm(PW) − điểm(P) − điểm(W) + điểm(A); I âm cho thấy lợi ích kết hợp lớn hơn phép cộng trên cùng cửa sổ. Điều kiện thực dụng là PW phải thắng **cả P lẫn W** về điểm, giữ tiện nghi và không dời tải sang sau cửa sổ. Đo tới hết sáng phục hồi, so nhiệt bồn ở cuối kỳ, kéo dài nếu còn chênh đáng kể. Nếu hai cơ chế ít khi hoạt động trong cùng một giai đoạn, báo lợi ích theo từng chế độ. Phương pháp thử cùng điều kiện và theo dõi nhiều KPI phù hợp với cách tiếp cận của bộ benchmark BOPTEST. Các con số quyết định phải lấy từ simulator cuộc thi. [BOPTEST](https://github.com/ibpsa/project1-boptest)

## 3. Học chọn B hoặc giữ v3 theo tình trạng nhiệt

Nếu preflush có lãi ở một số ca và lỗ ở ca khác, ghi nhãn từ các cặp A/B trên **tòa train**, theo từng buổi trước giờ làm và cả kỳ hồi phục. Dùng nhiệt độ ngoài trời đã quan sát, nhiệt khối nhà ước lượng, khoảng cách của phòng lạnh nhất tới mép dưới, cùng tải sưởi gần đây. Thử một cây quyết định nông chỉ bật hoặc bỏ qua B; dự đoán theo buổi để dễ đối chiếu với lợi ích thực. So với B và một ngưỡng tay trên tòa giữ riêng. C của Phase 5 hiện dự đoán giá trị nhiệt theo phòng; đích của thử nghiệm mới là chênh lệch điểm toàn cửa sổ giữa A và B. Hai pilot hiện tại chưa đủ để học bộ chọn. Chỉ tạo dữ liệu sau khi xác nhận có ca kích hoạt với lợi ích khác dấu.

## Quyết định

Có thể kiểm tra hướng 1 bằng replay ngay. Hướng 2 đợi kết quả độc lập. Hướng 3 chỉ đáng làm khi bộc lộ vấn đề chọn nhầm buổi để làm mát. Dữ liệu hiện tại chưa ủng hộ mở riêng một nhánh tìm thời điểm gas và máy lạnh cùng chạy toàn tòa. Cả ba hướng trên chưa có điểm Kaggle hay mức giảm xác nhận trên v3.
