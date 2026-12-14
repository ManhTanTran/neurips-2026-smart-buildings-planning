"""Lớp thử nghiệm nộp thẳng lên Kaggle, ghép trên HBD. Chỉ dùng quan sát và metadata của lượt hiện tại."""

import numpy as np


class HbdColdRamp:
    """Đêm lạnh: làm ấm sớm và từ từ thay vì dồn vào 0,5–3 giờ cuối.

    Ý tưởng từ lớp quy tắc ban đêm của notebook công khai cpu_b + occupancy (vietnguyen1004, Apache-2.0):
    khi trời rất lạnh, làm ấm chậm cần ít gió hơn nên kéo ít gió ngoài phải sưởi hơn.
    Không hạ sàn ban đêm (HBD vốn tắt AHU khi chưa cần làm ấm), nên không có phòng nào bị đẩy xuống dưới 0 °C.
    """

    # cpu_b dùng 23,7 K, nhưng HBD đã dồn sưởi vào giờ cuối ngay cả khi ngoài trời chỉ khoảng 272 K
    # (Fairbanks, building_train_8), nên ngưỡng ở đây nới ra để lớp có tác dụng ở các đêm lạnh vừa.
    COLD_BELOW_K = 15.0     # trời lạnh khi gió ngoài thấp hơn mép dưới dải tiện nghi quá mức này
    COLD_LEAD_HOURS = 5.0   # bắt đầu làm ấm trước giờ làm bấy nhiêu giờ trong đêm lạnh

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        if now:
            self.ramp_cold = None
            return low, high, now, engaged
        wait = self._hours_to_start(hour, day)
        if engaged or not 0.0 < wait <= self.COLD_LEAD_HOURS:
            return low, high, now, engaged
        if getattr(self, "ramp_cold", None) is None:
            outside = [self._kelvin(obs[i], "outside_air_temperature_sensor", 290.0)
                       for i in self.outside_col if i is not None]
            self.ramp_cold = bool(outside) and float(np.mean(outside)) < self.comfort[0] - self.COLD_BELOW_K
        if not self.ramp_cold:
            return low, high, now, engaged
        margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise, self.BASE_MARGIN, self.MAX_MARGIN)
        comfort_low = self.comfort[0] + margin
        steps_left = max(1.0, wait * 12.0 - 3.0)
        # Phòng đã ấm hơn dải thì cứ để trôi; phòng lạnh chỉ được kéo lên một phần nhỏ mỗi bước.
        ramp = np.where(estimate < comfort_low, estimate + (comfort_low - estimate) / steps_left, low)
        if not np.isfinite(ramp).all():
            return low, high, now, engaged
        self.ramp_steps = getattr(self, "ramp_steps", 0) + 1
        return np.minimum(ramp, comfort_low), high, now, True
