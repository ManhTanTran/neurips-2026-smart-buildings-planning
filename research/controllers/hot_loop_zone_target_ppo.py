"""Phần bù mục tiêu nhiệt độ do một actor PPO nhỏ điều khiển."""

import numpy as np


def adjust_targets(low, high, temperature, comfort_band, delta):
    """Dịch riêng biên sưởi hoặc làm mát gần phòng nhất, trong dải tiện nghi."""
    cold, warm = comfort_band
    heating = temperature <= (cold + warm) / 2
    new_low = np.where(heating, np.clip(low + delta, cold, high - .05), low)
    new_high = np.where(heating, high, np.clip(high - delta, low + .05, warm))
    return new_low, new_high


class ZoneTargetHead:
    limit_k = .15
    std = .65

    def configure_head(self, weights, rng=None):
        self.actor_weights = np.asarray(weights, dtype=float).copy()
        self.actor_rng = rng
        self.head_step = 0
        self.head_blocks = []
        self.adjusted_steps = 0
        self.delta_k = 0.0

    def _band(self, obs, temperature):
        low, high, mode = super()._band(obs, temperature)
        cold, warm = self.comfort_band
        if self.head_step % 6 == 0:
            demand = np.mean(temperature < cold + .4) - np.mean(temperature > warm - .4)
            hour = self._hour(obs)
            angle = 2 * np.pi * hour / 24
            features = np.array([1., demand, np.sin(angle), np.cos(angle)])
            mean = float(self.actor_weights @ features)
            latent = mean if self.actor_rng is None else self.actor_rng.normal(mean, self.std)
            self.delta_k = self.limit_k * float(np.tanh(latent))
            self.head_blocks.append((features, latent, mean))
        self.head_step += 1
        if not mode or self.occupancy_index is None or obs[self.occupancy_index] <= 0:
            return low, high, mode
        if self.delta_k == 0:
            return low, high, mode
        # Bỏ qua chế độ phục hồi/ngoài giờ có band nằm ngoài miền tiện nghi.
        valid = (low >= cold) & (high <= warm) & (high - low > .1)
        if not valid.any():
            return low, high, mode
        new_low, new_high = adjust_targets(low, high, temperature, (cold, warm), self.delta_k)
        lo, hi = np.where(valid, new_low, low), np.where(valid, new_high, high)
        if np.any(lo != low) or np.any(hi != high):
            self.adjusted_steps += 1
        return lo, hi, mode

