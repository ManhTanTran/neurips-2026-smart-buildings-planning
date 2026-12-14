"""Hiệu chỉnh có giới hạn cho nhiệt độ gió hồi khi xếp hạng phương án AHU."""

import numpy as np


class FlowWeightedReturn:
    """Dùng lưu lượng của chính từng phương án để ước lượng nhiệt độ hồi."""

    return_limit_k = 1.0

    def _candidate_objectives(self, group, temperature, free, low, high, max_flow, outside, water):
        choices = super()._candidate_objectives(group, temperature, free, low, high,
                                                max_flow, outside, water)
        if self.return_limit_k == 0:
            return choices

        zone_t = temperature[group]
        conductance = choices["conductance"]  # bằng lưu lượng nhân nhiệt dung không khí
        total = conductance.sum(axis=1)
        area_temp = float(np.average(zone_t, weights=self.zone_area[group]))
        flow_temp = np.divide(conductance @ zone_t, total,
                              out=np.full_like(total, area_temp), where=total > 0)
        offset = np.clip(flow_temp - area_temp, -self.return_limit_k, self.return_limit_k)
        mixed = choices["mixed"] + choices["recirc"] * offset
        supply = np.minimum(mixed, choices["setpoint"])
        air = supply[:, None]

        # Giữ đề xuất damper/áp suất của mỗi hàng. Tính lại lượng nhiệt khả thi
        # và mức vi phạm tiện nghi cho đúng nhiệt độ gió của hàng đó.
        response = self.theta[group, 5]
        lo, hi = low[group], high[group]
        drift = free[group]
        desired_heat = np.maximum((lo - zone_t - drift) * 1000.0 / response
                                  + conductance * (lo - air), 0.0)
        max_heat = np.minimum(conductance * np.maximum(self.MAX_DISCHARGE_K - air, 0.0),
                              self.WATER_VALVE_CAPACITY * np.sqrt(20.0) * np.maximum(water - air, 0.0))
        reheat = np.minimum(desired_heat, max_heat)
        predicted = ((zone_t + drift + response * (conductance * air + reheat) / 1000.0)
                     / (1.0 + response * conductance / 1000.0))
        violation = np.maximum(lo - predicted, 0.0) + np.maximum(predicted - hi, 0.0)
        fan = total / self.AIR_CAPACITY * choices["pressure"] * (2.0 - choices["recirc"]) / .9
        cooling = total * np.maximum(mixed - supply, 0.0) / 3.5
        objective = (fan + cooling + self.parameters["gas_cost_ratio"] * reheat.sum(axis=1)
                     + self.parameters["comfort_cost"] * (violation + 2.0 * violation**2).sum(axis=1))
        choices.update(mixed=mixed, supply=supply, reheat=reheat, predicted=predicted, objective=objective)
        return choices

