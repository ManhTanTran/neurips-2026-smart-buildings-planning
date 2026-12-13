# Lớp v21: cân điện và gas đúng theo giá/carbon từng giờ của hàm điểm cuộc thi.
"""Trọng số điện–gas theo giờ, lấy nguyên hằng số của hàm điểm (không cần train).

Hàm điểm phạt mỗi W điện và mỗi W gas theo
    w(t) = 0.2 * giá(t) / (giá_điện(t)*Me + giá_gas*Mg) + 0.2 * carbon(t) / (carbon_điện(t)*Me + carbon_gas*Mg)
với Me = 80 kW/AHU, Mg = 205 kW/AHU. Giá điện ngày thường 16/18/20 cent theo giờ, cuối tuần 16 cent,
carbon điện 88–105 g/kWh theo giờ. Vì vậy 1 W điện đắt hơn 1 W gas từ 1,94 lần (đêm) đến 2,24 lần (15h).
HBD dùng một hằng ELECTRIC_WEIGHT do CMA-ES chọn. Lớp này giữ đúng mức CMA làm trung bình giờ làm
ngày thường và chỉ nhân thêm hình dạng theo giờ của hàm điểm. Phạt tiện nghi tính theo W gas, nên
COMFORT_W_PER_K cũng được nhân theo nghịch đảo trọng số gas của giờ đó để giữ đúng tỉ lệ với điểm.
"""

import numpy as np

V12Final = SubmissionPolicy


def _reward_weights(price, carbon, me=80.0, mg=205.0):
    gas_price = 7.717 / 293.07107          # USD/kWh, trung bình 12 tháng của hàm điểm
    gas_carbon = 53.12 / 293.07107         # kg/kWh
    cost_scale = price * me + gas_price * mg
    carbon_scale = carbon * me + gas_carbon * mg
    elec = price / cost_scale + carbon / carbon_scale
    gas = gas_price / cost_scale + gas_carbon / carbon_scale
    return elec, gas


class TimeOfUsePrice:
    USE_TOU_PRICE = True
    TOU_REFERENCE_HOURS = (6, 19)          # giờ tiện nghi ngày thường, nơi CMA đã chỉnh ELECTRIC_WEIGHT
    CARBON_G_PER_KWH = np.array([
        88.19666493, 87.79190866, 87.87607686, 87.83054163, 88.00279618, 88.19648183,
        89.70663283, 93.97947901, 98.85868291, 100.7853521, 101.3866866, 101.7795612,
        102.5919168, 103.4403736, 104.1380294, 104.7359292, 102.0714466, 97.04226176,
        93.57895651, 92.46355045, 91.72914657, 90.69209747, 89.76552213, 88.99950995])
    WEEKDAY_CENTS = np.array([16.0] * 6 + [18.0] * 6 + [20.0] * 7 + [16.0] * 5)
    WEEKEND_CENTS = np.full(24, 16.0)

    def reset(self):
        super().reset()
        carbon = self.CARBON_G_PER_KWH / 1000.0
        wd_e, wd_g = _reward_weights(self.WEEKDAY_CENTS / 100.0, carbon)
        we_e, we_g = _reward_weights(self.WEEKEND_CENTS / 100.0, carbon)
        lo, hi = self.TOU_REFERENCE_HOURS
        ratio_ref = float(np.mean(wd_e[lo:hi] / wd_g[lo:hi]))
        gas_ref = float(np.mean(wd_g[lo:hi]))
        base_e = type(self).ELECTRIC_WEIGHT
        base_c = type(self).COMFORT_W_PER_K
        self.tou_electric = {True: base_e * (wd_e / wd_g) / ratio_ref, False: base_e * (we_e / we_g) / ratio_ref}
        self.tou_comfort = {True: base_c * gas_ref / wd_g, False: base_c * gas_ref / we_g}
        self.ELECTRIC_WEIGHT = base_e
        self.COMFORT_W_PER_K = base_c

    def _targets(self, obs, estimate, hour, day):
        if self.USE_TOU_PRICE:
            try:
                index = int((float(hour) + 1e-6) % 24.0)
                workday = day is None or int(day) <= 4
                self.ELECTRIC_WEIGHT = float(self.tou_electric[workday][index])
                self.COMFORT_W_PER_K = float(self.tou_comfort[workday][index])
            except Exception:
                self.ELECTRIC_WEIGHT = type(self).ELECTRIC_WEIGHT
                self.COMFORT_W_PER_K = type(self).COMFORT_W_PER_K
        return super()._targets(obs, estimate, hour, day)


class SubmissionPolicy(TimeOfUsePrice, V12Final):
    pass
