"""Tạo đặc trưng P3 chỉ từ cảm biến đã ghi và metadata công khai."""

import hashlib
import json
from pathlib import Path

import numpy as np

from .base_policy import ColdTankPolicy, ROOT, bounded_rls, storage_temperature_step
from .rollout import save_rollout

P2 = ROOT / "experiments/occupancy/p2"
P3 = ROOT / "experiments/occupancy/p3"
FEATURES = ("temp_k", "delta_k", "thermal_error_k", "ahu_centered_error_k", "ahu_mean_error_k",
            "temp_relative_to_ahu_k", "outside_k", "supply_estimate_k", "area_m2", "exterior_fraction",
            "headcount_per_room", "headcount_delta", "hour_sin", "hour_cos", "comfort", "ahu_on",
            *(f"flow_lag_{i}" for i in range(6)), *(f"reheat_kw_lag_{i}" for i in range(6)))


def group_mean(values, groups, weights):
    mean = np.empty_like(values)
    for group in np.unique(groups):
        members = groups == group
        mean[:, members] = np.average(values[:, members], axis=1, weights=weights[members])[:, None]
    return mean


def observed_hvac(obs, fields, ahu_ids, groups, area, zone, ahu):
    temperature = zone[:, :, 0]
    denormalized = {name: obs[:, i] for i, name in enumerate(fields)}
    recirculation = np.column_stack([
        denormalized[f"ahs_{name}_recirculation_percentage_command"] for name in ahu_ids
    ]).clip(0., 1.)[:, groups]
    ahu_temp, ahu_flow, outside, run = (ahu[:, groups, i] for i in range(4))
    mixed = recirculation * group_mean(temperature, groups, area) + (1 - recirculation) * outside
    supply = np.where(run > .5, np.minimum(ahu_temp, mixed), mixed)
    demand = zone[:, :, 1] * zone[:, :, 2]
    flow = np.zeros_like(demand)
    for group in np.unique(groups):
        members = groups == group
        subtotal = demand[:, members].sum(axis=1, keepdims=True)
        flow[:, members] = demand[:, members] * ahu_flow[:, members] / np.maximum(subtotal, 1e-6)
    water_temp = denormalized["hws_supply_water_temperature_sensor"][:, None]
    water_pressure = denormalized["hws_differential_pressure_sensor"][:, None].clip(0., 20.)
    conductance = flow * ColdTankPolicy.AIR_CAPACITY
    reheat = ColdTankPolicy.WATER_VALVE_CAPACITY * zone[:, :, 3] * np.sqrt(water_pressure)
    reheat *= np.maximum(water_temp - supply, 0.)
    reheat = np.minimum(reheat, conductance * np.maximum(ColdTankPolicy.MAX_DISCHARGE_K - supply, 0.))
    return flow, reheat, supply, outside, run


def controller_residual(temperature, flow, reheat, supply, outside, comfort, area, exterior):
    """Dùng phương trình ARX của ColdTank với thông số cập nhật từ quan sát quá khứ."""
    delta = np.diff(temperature, axis=0, prepend=temperature[:1])
    conductance = flow * ColdTankPolicy.AIR_CAPACITY
    gain = np.clip(300000. / (3800. * area + 21000. * np.sqrt(area)), .08, 2.5) * .825
    ua = 18. + 3. * np.sqrt(area) * exterior
    theta = np.stack((gain * area * .002, gain * ua * .02, np.full_like(gain, .7), -.7 * gain,
                      gain * area * .008, gain), axis=1)
    n = temperature.shape[1]
    covariance = np.broadcast_to(np.diag([.12, .2, .15, .3, .16, .8]), (n, 6, 6)).copy()
    lower = np.column_stack((np.tile([-2., 0., 0., -4., 0.], (n, 1)), .25 * gain))
    upper = np.column_stack((np.tile([2., 10., .99, 0., 2.], (n, 1)), 4 * gain))
    residual = np.zeros_like(temperature, dtype=np.float32)
    drift = np.zeros(n)
    forgetting = float(ColdTankPolicy.DEFAULTS.get("forgetting_factor", .997))
    rate = float(ColdTankPolicy.DEFAULTS["disturbance_rate"])
    for t in range(1, len(temperature)):
        old, now = temperature[t - 1:t + 1]
        predicted = storage_temperature_step(old, delta[t - 1], conductance[t - 1], supply[t - 1],
                                              reheat[t - 1], conductance[t], supply[t], reheat[t],
                                              outside[t - 1], comfort[t - 1], theta, drift)
        residual[t] = now - predicted
        prior_power = conductance[t - 1] * (supply[t - 1] - old) + reheat[t - 1]
        power = conductance[t] * (supply[t] - now) + reheat[t]
        x = np.column_stack((np.ones(n), np.clip((outside[t - 1] - now) / 20., -5., 5.),
                             np.clip(delta[t - 1], -8., 8.), np.clip(prior_power / 1000., -100., 100.),
                             np.full(n, float(comfort[t - 1])), power / 1000.))
        max_row = np.abs(covariance).sum(axis=2).max(axis=1).clip(1.e-12)
        covariance *= np.minimum(1., 10. / max_row)[:, None, None]
        theta, covariance = bounded_rls(theta, covariance, x, delta[t] - drift, lower, upper, forgetting)
        theta[:, 3] = np.maximum(theta[:, 3], -.99 * theta[:, 5])
        error = np.clip(delta[t] - np.einsum("ij,ij->i", x, theta), -5., 5.)
        drift = (1. - rate) * drift + rate * error
    return delta, residual


def lag(value, steps):
    return value[np.maximum(np.arange(len(value)) - steps, 0)]


def features(data):
    obs, fields = data["observations"], data["observation_names"]
    zone, ahu = data["zone_sensors"], data["ahu_sensors"]
    area, exterior, groups = data["room_area_m2"], data["room_exterior_fraction"], data["room_ahu"]
    minute, comfort = data["minute_of_day"], data["comfort_mode_now"]
    totals, change = data["num_occupants"], data["occupant_delta"]
    flow, heat, supply, outside, run = observed_hvac(obs, fields, data["ahu_ids"], groups, area, zone, ahu)
    temperature = zone[:, :, 0]
    delta, residual = controller_residual(temperature, flow, heat, supply, outside, comfort, area, exterior)
    common = group_mean(residual, groups, np.ones_like(area))
    temp_relative = temperature - group_mean(temperature, groups, area)
    hour_phase = minute * (2 * np.pi / 1440)
    matrix = np.stack(np.broadcast_arrays(temperature, delta, residual, residual - common, common,
                      temp_relative, outside, supply, area, exterior, totals[:, None] / len(area),
                      change[:, None], np.sin(hour_phase)[:, None], np.cos(hour_phase)[:, None],
                      comfort[:, None], run, *(lag(flow, i) for i in range(6)),
                      *(lag(heat / 1000., i) for i in range(6))), axis=-1).astype(np.float32)
    if matrix.shape[-1] != len(FEATURES) or not np.isfinite(matrix).all():
        raise ValueError("Đặc trưng P3 có sai kích thước hoặc giá trị lỗi.")
    return matrix


def episodes():
    verified = json.loads((P2 / "verified.json").read_text(encoding="utf-8"))
    audit = json.loads((P2 / "independent-audit.json").read_text(encoding="utf-8"))
    rows = verified["rollouts"]
    if len(rows) != 100 or audit["rollouts"] != 100 or audit["failures"]:
        raise ValueError("Cần đủ 100 lượt P2 đã kiểm định.")
    groups = {part: [row for row in rows if row["split"] == part] for part in ("train", "selection")}
    train, selection = groups.values()
    if (len(train), len(selection)) != (80, 20) or len({row["seed"] for row in rows}) != 100:
        raise ValueError("Số lượt theo nhóm hoặc seed không khớp P2.")
    if {row["building"] for row in train} & {row["building"] for row in selection}:
        raise ValueError("Tòa chọn mô hình trùng tòa huấn luyện.")
    return train, selection


def prepare(row):
    path = P3 / "features" / f"{row['seed']}.npz"
    source = P2 / row["path"]
    key = hashlib.sha256(Path(__file__).read_bytes() + source.read_bytes()).hexdigest()
    if path.is_file():
        with np.load(path, allow_pickle=False) as cache:
            if str(cache["key"]) == key:
                return path
    with np.load(source, allow_pickle=False) as data:
        x = features(data)
        # Nhãn dùng làm mục tiêu và chấm điểm, nằm ngoài hàm tạo đặc trưng.
        labels = data["labels"]
        save_rollout(path, dict(key=key, x=x, labels=labels, ahu=data["room_ahu"],
                               total=data["num_occupants"], minute=data["minute_of_day"]))
    return path


if __name__ == "__main__":
    train, selection = episodes()
    for index, row in enumerate((*train, *selection), start=1):
        prepare(row)
        if index % 10 == 0:
            print(f"Đã chuẩn bị đặc trưng {index}/100 lượt.", flush=True)
