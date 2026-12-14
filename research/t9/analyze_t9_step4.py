"""Phân tích Bước 4 T9 từ đúng hai tệp K1, độc lập với simulator."""

import argparse
import csv
from dataclasses import dataclass
from hashlib import file_digest
import itertools
import json
from pathlib import Path

import numpy as np

DOMINANT = "building_train_5/fairbanks_5"
STOPS = np.array([294.25, 296., 295., 294.25, 293., 292.])
TAU = (0., .002, .005, .01, .02, .05, .10, .20, np.inf)
RISK = (0., .5, 1., 2.)
# Hằng số reward công khai. Đơn vị của điện là USD và kg CO2 trên mỗi kWh.
CARBON = np.array([88.19666493, 87.79190866, 87.87607686, 87.83054163,
                   88.00279618, 88.19648183, 89.70663283, 93.97947901,
                   98.85868291, 100.7853521, 101.3866866, 101.7795612,
                   102.5919168, 103.4403736, 104.1380294, 104.7359292,
                   102.0714466, 97.04226176, 93.57895651, 92.46355045,
                   91.72914657, 90.69209747, 89.76552213, 88.99950995]) / 1000
PRICE = np.array([.16] * 6 + [.18] * 6 + [.20] * 7 + [.16] * 5)
GAS_PRICE = np.mean([9.02, 8.35, 7.77, 7.26, 6.69, 6.86, 6.77, 6.76,
                     6.99, 7.19, 7.96, 8.98]) / 293.07107
GAS_CARBON = 53.12 / 293.07107
EPS = 1e-10


@dataclass(frozen=True)
class Night:
    case: str
    step: int
    weekday: int
    hours: float
    area: float
    perimeter: float
    room: np.ndarray
    mass: float
    day_heat: float
    day_cool: float
    weather: np.ndarray
    past: np.ndarray
    scores: np.ndarray
    recovery: np.ndarray
    reheat: np.ndarray

    @property
    def building(self):
        return self.case.split("/")[0]


OBSERVATIONS = ("ahu_off", "observed_room_k", "mass_k", "oat_k", "fan_kwh")


def load_nights(csv_path, npz_path):
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    with np.load(npz_path, allow_pickle=False) as z:
        fields = list(z["fields"])
        traces = dict(zip(map(tuple, z["keys"]), z["hourly"], strict=True))
        baselines = dict(zip(z["baseline_cases"], z["baseline_hourly"], strict=True))
    groups = {}
    for row in rows:
        groups.setdefault((row["case"], int(row["start_step"])), []).append(row)
    if len(rows) != 432 or len(traces) != 432 or len(groups) != 72 or len(baselines) != 12:
        raise ValueError("Cần đầu ra K1 hoàn tất với 432 dòng, 72 đêm và 12 ca.")
    features = ("weekday", "history_hours", "floor_m2", "perimeter_m", "room_min_k", "room_mean_k",
                "room_max_k", "mass_k", "day_heat_cmd_kwh", "day_cool_cmd_kwh",
                *(f"oat_lag_{i:02d}_k" for i in range(1, 25)))
    result = []
    score_col = fields.index("score")
    past_columns = [fields.index(name) for name in OBSERVATIONS]
    for (case, step), group in sorted(groups.items()):
        group.sort(key=lambda row: int(row["level"]))
        head = group[0]
        if ([int(row["level"]) for row in group] != list(range(6))
                or len({row["occupancy_sha"] for row in group}) != 1
                or any(any(row[name] != head[name] for name in features) for row in group)):
            raise ValueError(f"Dữ liệu ghép cặp không nhất quán ở {case}, bước {step}.")
        interval = np.array([[float(row[name]) for name in ("score_288", "score_132", "reheat_04_09_kwh")]
                             for row in group])
        if not np.isfinite(interval).all() or interval[0, 0] <= EPS or step % 12:
            raise ValueError(f"Nhãn hoặc cửa sổ không hợp lệ ở {case}, bước {step}.")
        for row, (score, recovery, _) in zip(group, interval, strict=True):
            hourly = traces[case, str(step), row["level"]][:, score_col]
            if not np.allclose([hourly[:24].sum(), hourly[24:].sum()], [score, recovery], atol=1e-10):
                raise ValueError(f"Điểm CSV lệch trace ở {case}, bước {step}, M{row['level']}.")
        cutoff = step // 12
        past = baselines[case][max(0, cutoff - 72):cutoff, past_columns]
        values = [float(head[key]) for key in features[:10]]
        weekday, hours, area, perimeter, low, mean, high, mass, heat, cool = values
        if not np.isclose(hours, cutoff):
            raise ValueError(f"Mốc lịch sử không khớp tại {case}, bước {step}.")
        past_weather = np.array([float(head[name] or "nan") for name in features[10:]])
        result.append(Night(case, step, int(weekday), hours, area, perimeter, np.array([low, mean, high]),
                            mass, heat, cool, past_weather, past, *interval.T))
    return result


def physical_priors(area, perimeter):
    # Tâm hình học dải log của vật liệu công khai và tỷ lệ hình học ba nút.
    conductivity = np.sqrt(.15 * .55)
    u = 1 / (.10 / conductivity + .299)
    capacitance = np.array([area * 3. * 1.2 * 1006.,
                            max(.1 * 3. * perimeter * np.sqrt(350. * 2400.) * 950., .35 * area * 1e5),
                            area * .10 * 5e5]) / 3.6e6  # kWh/K
    links = np.array([u * 3. * perimeter, 2. * area, 1.5 * area]) / 1000  # kW/K
    return capacitance, links


def passive(state, outside, degree, capacity, links):
    air, wall, slab = state
    shell, wall_link, slab_link = links
    aw = wall_link * (wall - air)
    af = slab_link * (slab - air)
    return np.array((aw + af + degree, shell * (outside - wall) - aw, -af)) / capacity


def fit_two_scales(past, capacity, links):
    off, room, mass, outside, _ = past.T
    # Dùng khoảng một giờ giữa trung điểm hai giờ đều tắt AHU (21:00–04:00).
    # Mốc 19:00 nên một dãy cắt từ đuôi có giờ xác định không cần lịch người.
    hour = (19 - len(past) + np.arange(len(past))) % 24
    valid = ((off[:-1] >= 1 - EPS) & (off[1:] >= 1 - EPS)
             & ((hour[:-1] >= 21) | (hour[:-1] < 4)) & (np.abs(room[:-1] - outside[:-1]) >= 1.))
    if np.count_nonzero(valid) < 5:
        return 1., 1., False
    state = np.array((room[:-1][valid], mass[:-1][valid], mass[:-1][valid]))
    outside = .5 * (outside[:-1][valid] + outside[1:][valid])
    target = room[1:][valid]
    best = (float("inf"), 1., 1.)
    for shell_scale, thermal_scale in itertools.product((.5, .75, 1., 1.5, 2.), repeat=2):
        trial_capacity = capacity[:, None] * np.array([1., thermal_scale, thermal_scale])[:, None]
        trial_links = links[:, None] * np.array([shell_scale, 1., 1.])[:, None]
        forecast = state.copy()
        for _ in range(12):
            forecast += passive(forecast, outside, 0., trial_capacity, trial_links) / 12
        loss = np.mean((forecast[0] - target) ** 2)
        loss += .025 * (np.log2(shell_scale) ** 2 + np.log2(thermal_scale) ** 2)
        if loss < best[0]:
            best = (float(loss), shell_scale, thermal_scale)
    return best[1], best[2], True


def project(night):
    if night.hours < 24:
        return None, "lịch sử dưới 24 giờ", False
    if (not np.isfinite(np.r_[night.room, night.mass, night.weather, night.area, night.perimeter,
                             night.day_heat, night.day_cool, night.past.ravel()]).all()
            or min(night.area, night.perimeter) <= 0 or not np.all(np.diff(night.room) >= 0)
            or np.any((night.room < 250.) | (night.room > 330.))
            or np.any((night.weather < 210.) | (night.weather > 350.))):
        return None, "quan sát thiếu hoặc lỗi", False

    capacity, links = physical_priors(night.area, night.perimeter)
    shell_scale, thermal_scale, calibrated = fit_two_scales(night.past, capacity, links)
    links[0] *= shell_scale
    capacity[1:] *= thermal_scale
    history = night.weather[::-1]
    # Các giờ gần nhất của hôm qua ở lag 25–27, nằm trước 19:00 hiện tại.
    drift = (history[-3:].mean() - night.past[-27:-24, 3].mean()) if len(night.past) >= 27 else 0.
    forecast = history + drift
    observed_fan = night.past[:, 4]
    active_fan = observed_fan[observed_fan > EPS]
    fan_day = float(np.median(active_fan)) if active_fan.size else .001 * night.area
    ahu = max(1, round(night.area / 1500))  # Chuẩn hóa gần đúng từ diện tích, không có số AHU trong K1.
    state = np.repeat([[night.room[1]], [night.mass], [night.mass]], 6, axis=1)
    kwh_per_airflow = 2 * 200 / (.9 * 1000)
    degrees = 1.2 * 1006 / 1000
    spread_cold = night.room[1] - night.room[0]
    spread_hot = night.room[2] - night.room[1]
    score = np.zeros(6)
    risk = np.zeros(6)
    levels = np.arange(6)
    for index, outside in enumerate(forecast):
        hour = (19 + index) % 24
        day = (night.weekday + (19 + index) // 24) % 7
        tariff = PRICE[hour] if day < 5 else .16
        carbon = CARBON[hour]
        elec_weight = .2 * (tariff / (80 * tariff + 205 * GAS_PRICE)
                            + carbon / (80 * carbon + 205 * GAS_CARBON)) / ahu
        gas_weight = .2 * (GAS_PRICE / (80 * tariff + 205 * GAS_PRICE)
                           + GAS_CARBON / (80 * carbon + 205 * GAS_CARBON)) / ahu
        comfort_mode = 6 <= hour < 19  # Khung tiện nghi công khai, không tái tạo số người.
        for tick in range(12):
            elapsed = index + tick / 12
            wait = 11 - elapsed
            air = state[0]
            m0 = ((levels == 0) & (0 < wait <= 3.5) & (air + spread_hot >= 296.25)
                  & (history.mean() > 292.))
            extra = (levels > 0) & (0 < wait <= 11) & ((levels < 4) | (wait > 1))
            gap = air - outside
            enabled = (m0 | extra) & (outside < 295.5) & (gap >= (2. if wait > 3.5 else 1.))
            airflow = np.where(enabled, np.minimum(.003 * night.area, 20. * ahu), 0.)
            air_kwh = airflow * degrees * np.maximum(gap, 0.)
            removable = 12 * capacity[0] * np.maximum(0., air - spread_cold - np.maximum(STOPS, outside))
            actual = np.minimum(air_kwh, removable)
            fan = np.divide(actual * kwh_per_airflow, degrees * gap, out=np.zeros(6), where=gap > 0)
            internal = .002 * night.area if comfort_mode else 0.
            trial = state + passive(state, outside, internal - actual, capacity[:, None], links[:, None]) / 12
            heat = (np.minimum(np.maximum(294. - trial[0], 0.), 1.5) * capacity[0]
                    if comfort_mode else np.zeros(6))
            cool = (np.minimum(np.maximum(trial[0] - 297., 0.), 1.5) * capacity[0]
                    if comfort_mode else np.zeros(6))
            trial[0] += (heat - cool) / capacity[0]
            violation = (np.maximum(294. - (trial[0] - spread_cold), 0.)
                         + np.maximum(trial[0] + spread_hot - 297., 0.)) if comfort_mode else np.zeros(6)
            shortfall = np.where(violation <= 5., violation / 5., 1. + ((violation - 5.) / 5.) ** 2)
            energy = (fan + (fan_day if comfort_mode else 0.)) / 12 + cool / 3.5
            score += 12 * (elec_weight * energy + gas_weight * heat / .8) + .6 * shortfall
            if 4 <= hour < 9:
                risk += 12 * gas_weight * heat / .8
            state = trial
    if not np.isfinite(np.r_[score, risk, state.ravel()]).all() or score[0] <= EPS:
        return None, "dự báo không hữu hạn hoặc mẫu số lỗi", calibrated
    gain = (score[0] - score) / score[0]
    cold = np.maximum(risk - risk[0], 0.) / score[0]
    return np.array((gain, cold)), None, calibrated


def candidate_levels(nights, projections, tau, risk):
    picks = []
    exclusions = []
    case = None
    for night, (projection, _, _) in zip(nights, projections, strict=True):
        if night.case != case:
            case, exclusions = night.case, []
        excluded = min(exclusions[-3:], default=6)
        level = 0
        if projection is not None:
            gains, penalty = projection
            merit = gains - risk * penalty
            allowed = merit[:excluded]
            best = max(allowed)
            # Gần nhau trong 0,05 điểm phần trăm dự báo thì ưu tiên mức ấm hơn.
            if best > tau:
                level = next(i for i, value in enumerate(allowed) if value > tau and value >= best - .0005)
        picks.append(level)
        # Ở quyết định sau, nhiệt đo 04–09 của nhánh đã chọn đã nằm trong quá khứ.
        # Hệ số diện tích cố định: 0,02 kWh nhiệt/m² là mức sưởi đáng kể.
        exclusions.append(level if level > 0 and night.reheat[level] >= .02 * night.area else 6)
    return np.array(picks)


def rule_options(nights):
    # Khi đạt cả hai ngưỡng, chọn mức cố định; lịch sử/đầu vào lỗi luôn về M0.
    extract = np.array([(np.mean(n.weather[:3]), n.room[1] - np.mean(n.weather[:3]))
                        if n.hours >= 24 else (np.nan, np.nan) for n in nights])
    for level, oat, gap in itertools.product(range(1, 6), (278., 284., 289., 293., 295.5, np.inf),
                                              (1., 2., 4., 6., 9., -np.inf)):
        active = (extract[:, 0] <= oat) & (extract[:, 1] >= gap)
        yield (level, oat, gap), np.where(active, level, 0)
    yield (0, np.inf, -np.inf), np.zeros(len(nights), dtype=int)


def measure(nights, picks, indices):
    rows = [nights[i] for i in indices]
    picked = picks[indices]
    score = np.array([n.scores for n in rows])
    rec = np.array([n.recovery for n in rows])
    x = np.arange(len(rows))
    delta = score[x, picked] - score[:, 0]
    best = score.min(axis=1) - score[:, 0]
    increases = delta / score[:, 0]
    worst = int(np.argmax(increases))
    total = float(score[:, 0].sum())
    rec_base = float(rec[:, 0].sum())
    return dict(nights=len(rows), investigated=int(np.count_nonzero(picked)),
                beneficial_nights=int(np.count_nonzero(best < -EPS)),
                baseline=total, delta=float(delta.sum()), gain_pct=float(-100 * delta.sum() / total),
                ceiling_pct=float(-100 * best.sum() / total),
                ceiling_share_pct=float(100 * delta.sum() / best.sum()) if best.sum() < -EPS else None,
                wrong_nights=int(np.count_nonzero(delta > EPS)),
                missed_benefit=int(np.count_nonzero((best < -EPS) & (delta >= -EPS))),
                worst=dict(case=rows[worst].case, start_step=rows[worst].step, level=int(picked[worst]),
                           increase_pct=float(100 * increases[worst])),
                recovery_gain_pct=float(100 * (1 - rec[x, picked].sum() / rec_base)) if rec_base > EPS else None)


def cross_validate(nights, options, groups):
    labels = np.asarray(groups)
    scores = np.asarray([night.scores for night in nights])
    predicted = np.zeros(len(nights), dtype=int)
    folds = []
    for label in sorted(set(labels)):
        train = np.flatnonzero(labels != label)
        test = np.flatnonzero(labels == label)
        # Các cấu hình không học từ nhãn; chọn trên tổng dự đoán của các nhóm train.
        # Khi hòa trong sai số số học, ưu tiên ít đêm đổi và tổng mức ấm hơn.
        best = min(options, key=lambda item: (round(float(scores[train, item[1][train]].sum()), 10),
                                               np.count_nonzero(item[1][train]), item[1][train].sum()))
        params, levels = best
        predicted[test] = levels[test]
        folds.append(dict(held_out=label, training_groups=sorted(set(labels[train])),
                          params=[("vô cực" if p > 0 else "âm vô cực") if not np.isfinite(p) else p for p in params],
                          **measure(nights, predicted, test)))
    return predicted, dict(metrics=measure(nights, predicted, np.arange(len(nights))), folds=folds)


def evaluate(nights):
    projections = [project(n) for n in nights]
    # Đặt lựa chọn thận trọng trước để phá hòa giữa các cấu hình tương đương trên train.
    planner = [((tau, risk), candidate_levels(nights, projections, tau, risk))
               for tau, risk in itertools.product(reversed(TAU), reversed(RISK))]
    fixed = [((m,), np.full(len(nights), m)) for m in range(6)]
    rule = list(rule_options(nights))
    fallback = {}
    for _, reason, _ in projections:
        if reason:
            fallback[reason] = fallback.get(reason, 0) + 1
    modes = {}
    without = np.array([i for i, n in enumerate(nights) if n.case != DOMINANT])
    for name, groups in (("building", [n.building for n in nights]), ("case", [n.case for n in nights])):
        modes[name] = {}
        for model, options in (("M0", fixed[:1]), ("fixed", fixed), ("rule", rule), ("planner", planner)):
            picks, summary = cross_validate(nights, options, groups)
            summary["omit_at_scoring"] = measure(nights, picks, without)
            summary["predictions"] = [{"case": n.case, "start_step": n.step, "level": int(level)}
                                      for n, level in zip(nights, picks, strict=True)]
            modes[name][model] = summary
    return dict(cv=modes, fallback=fallback, calibrated=sum(item[2] for item in projections))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("npz", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    nights = load_nights(args.csv, args.npz)
    analysis = evaluate(nights)
    omitted = evaluate([night for night in nights if night.case != DOMINANT])
    result = dict(all=analysis, exclude_refit=omitted, excluded_case=DOMINANT,
                  inputs={path.name: disk_sha(path) for path in (args.csv, args.npz)},
                  analyzer_sha256=disk_sha(Path(__file__)))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                          encoding="utf-8", newline="\n")
    print(f"Đã đối chiếu {len(nights)} đêm và hoàn tất kiểm tra chéo bỏ từng tòa, từng ca.")


def disk_sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


if __name__ == "__main__":
    main()
