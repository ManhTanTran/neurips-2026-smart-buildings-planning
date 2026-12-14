"""Chạy bộ quan sát Phase 5 ở chế độ chỉ đọc để tính quyết định R0."""

import numpy as np


class DirectValueR0:
    def __init__(self, spec):
        if (spec["kind"] != "entity_mlp" or "direct_lambda" not in spec
                or tuple(spec["feature_names"]) != VALUE_FEATURE_NAMES):
            raise ValueError("Sai loại checkpoint hoặc sai thứ tự đặc trưng R0.")
        self.mean = np.asarray(spec["scaler_mean"], dtype=np.float64)
        self.scale = np.maximum(np.asarray(spec["scaler_scale"], dtype=np.float64), 1.e-6)
        self.value_layers = self._layers(spec)
        self.lambda_layers = self._layers(spec["direct_lambda"])

    @staticmethod
    def _layers(head):
        return tuple((np.asarray(w, dtype=np.float64), np.asarray(b, dtype=np.float64))
                     for w, b in zip(head["coefs"], head["intercepts"], strict=True))

    @staticmethod
    def _forward(x, layers):
        for w, b in layers[:-1]:
            x = np.tanh(x @ w + b)
        w, b = layers[-1]
        return (x @ w + b).reshape(-1)

    def predict(self, features):
        scaled = (features - self.mean) / self.scale
        return self._forward(scaled, self.value_layers), self._forward(scaled, self.lambda_layers)


def _r0_geometry_prior(geom):
    spec = PREFLUSH_GEOMETRY_PRIOR
    columns = [geom.feature_names.index(name) for name in spec["feature_names"]]
    x = geom.zone_features[:, columns].astype(np.float64)
    output = {}
    for name, target in spec["targets"].items():
        if target["kind"] != "ridge_linear":
            raise ValueError("Prior R0 phải dùng Ridge tuyến tính.")
        scale = np.maximum(np.asarray(target["scaler_scale"], dtype=np.float64), 1.e-9)
        predicted = ((x - target["scaler_mean"]) / scale) @ target["coef"] + target["intercept"]
        output[name] = np.clip(predicted, *target["clip_bounds"])
    return output


class R0Preflush:
    MEAN_LAMBDA_MIN = 0.3
    ZONE_LAMBDA_MIN = 0.5

    def reset(self):
        super().reset()
        self._r0_observer = None
        self._r0_ctx = []
        self._r0_oat = OATRollingTracker()
        self.r0_features = None
        self.r0_predictions = None

    def _decide(self, obs):
        if not self.PREFLUSH_ENABLED:
            return super()._decide(obs)

        obs = np.asarray(obs, dtype=float).reshape(-1)
        if not hasattr(self, "_r0_geom"):
            self._r0_geom = extract_building_geometry(self.meta)
            self._r0_model = DirectValueR0(PREFLUSH_VALUE_MODEL)
        geom = self._r0_geom
        if geom.used_fallback or geom.zones != self.zones:
            return super()._decide(obs)
        if self._r0_observer is None:
            self._r0_observer = AdaptiveRLSObserver(geom.area_m2, geom.ext_wall_length_m,
                                                   geom.int_wall_length_m, geom.neighbor_weights,
                                                   _r0_geometry_prior(geom))

        self.r0_features = self.r0_predictions = None
        reading = self._zone_temperatures(obs)
        oat = np.asarray([
            self._kelvin(obs[c], "outside_air_temperature_sensor", 290.0) if c is not None else 290.0
            for c in self.outside_col
        ])[self.zone_ahu]
        obs_count = float(obs[self.count_col]) if self.count_col is not None and not self.sense_dead else 0.0
        count = obs_count if np.isfinite(obs_count) and obs_count >= 0.0 else 0.0
        self._r0_oat_zone = oat
        self._r0_oat_stats = self._r0_oat.update(float(oat.mean()))
        observer = self._r0_observer
        if len(self.applied) >= 2 and len(self._r0_ctx) >= 2:
            record = self.applied[-2]
            previous_oat, previous_count = self._r0_ctx[-2]
            changed = len(self.applied) >= 3 and self.applied[-3][3] != record[3]
            observer.observe(reading, *record[:3], bool(record[3]), previous_oat, changed, previous_count)
        else:
            observer.observe(reading, np.zeros(self.nz), reading, np.zeros(self.nz), True, reading, False)

        # Dùng lệnh thật từ controller CMA để bù độ trễ của phép đo như Phase 5.
        self._r0_estimate = reading
        if self.applied and self._r0_ctx:
            record = self.applied[-1]
            load = observer.load + (observer.mode_step if record[3] else 0.0)
            projected = observer.predict_step(reading, *record[:3], load, observer.mass, self._r0_ctx[-1][0])
            self._r0_estimate = np.clip(projected, reading - 6.0, reading + 6.0)

        action = super()._decide(obs)
        self._r0_ctx.append((oat, count))
        if len(self._r0_ctx) > 4:
            del self._r0_ctx[0]
        return action

    def _choose_preflush(self, obs, estimate, outside, hour, day, wait):
        observer = self._r0_observer
        if observer is None:
            return False, "thiếu hình học Phase 5 khớp thứ tự phòng"
        if self.now_col is None or self.count_col is None or self.sense_dead:
            return False, "thiếu quan sát lịch hoặc số người cho R0"
        current_count = float(obs[self.count_col])
        u_ext, k_mass, u_int = observer.conductances()
        geom = self._r0_geom
        ext_ratio, corner = extract_geom_context(geom, self.nz)
        features = build_zone_value_features(
            temp=self._r0_estimate, mass=observer.mass, comfort=self.comfort, oat_z=self._r0_oat_zone,
            oat_ema24=self._r0_oat_stats[0], oat_trend6=self._r0_oat_stats[1], oat_swing24=self._r0_oat_stats[2],
            now_flag=bool(obs[self.now_col] > 0.5), wait_hours=wait, hour=hour, day=day,
            day_end=self.day_end, n_ahus=self.na, gain=observer.gain, u_ext=u_ext, k_mass=k_mass,
            u_int=u_int, area=geom.area_m2, ext_perim_ratio=ext_ratio, is_corner=corner,
            released=self.released, current_occ=current_count, peak_occ=self.peak,
        )
        value, lam = self._r0_model.predict(features)
        self.r0_features = features
        self.r0_predictions = value, lam
        mean_lam, max_lam = float(lam.mean()), float(lam.max())
        self.flush_diagnostic.update(lambda_mean=mean_lam, lambda_max=max_lam, value_mean=float(value.mean()))
        # Cổng nhiệt chung đã kiểm tra nhiệt độ ngoài trời trung bình 24 giờ.
        pick = mean_lam > self.MEAN_LAMBDA_MIN and max_lam > self.ZONE_LAMBDA_MIN
        return pick, "R0 dự báo làm mát có lợi" if pick else "lambda R0 dưới ngưỡng"
