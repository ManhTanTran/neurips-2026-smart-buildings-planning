"""Đo trần Pulse-coast từ trace nền, không thay đổi lệnh của policy."""

import numpy as np


MIN_COAST = 4
MAX_COAST = 9
MAX_SHIFT_K = 1.0
DAMPER_AT_FLOOR_SHARE = 0.75


def coast_steps(temperature, low, high, gain, coupling, load, mass, mass_rate,
                margin):
    """Dự báo số bước tắt sau một xung lý tưởng, với hai hướng sưởi/lạnh."""
    lower = np.maximum(low + margin, 274.0)
    upper = high - margin
    if np.any(lower >= upper):
        return 0
    counts = []
    for shifted in (np.maximum(temperature, lower + MAX_SHIFT_K),
                    np.minimum(temperature, upper - MAX_SHIFT_K)):
        temp = np.clip(shifted, lower, upper)
        thermal_mass = mass.copy()
        steps = 0
        for _ in range(MAX_COAST):
            temp = (temp + gain * (load + coupling * thermal_mass)) / (
                1.0 + gain * coupling
            )
            if not np.all((temp > lower) & (temp < upper)):
                break
            steps += 1
            thermal_mass += mass_rate * (temp - thermal_mass)
        counts.append(steps)
    return max(counts)


def instrument(base):
    """Ghi dự báo tại đúng lời gọi bộ điều phối của bản nền."""

    class LoggedPolicy(base):
        def _targets(self, obs, estimate, hour, day):
            low, high, now, engaged = super()._targets(obs, estimate, hour, day)
            self.pulse_measurements = {}
            self.pulse_in_comfort = now
            self.pulse_measure_window = now and hour < 17.5
            return low, high, now, engaged

        def _dispatch(self, group, temp, low, high, load, mass, outside, water,
                      max_flow, engaged):
            plan = super()._dispatch(group, temp, low, high, load, mass, outside,
                                     water, max_flow, engaged)
            low_load = bool(plan["run"]) and (
                np.mean(np.isclose(plan["damper"], self.DAMPER_FLOOR, atol=1e-6, rtol=0))
                >= DAMPER_AT_FLOOR_SHARE
            )
            steps = 0
            if (self.pulse_measure_window and low_load
                    and plan["pressure"] < self.PRESSURES[-1]):
                # Dải thực của simulator giữ nguyên ngay cả với các phòng được
                # CMA nới mục tiêu. Biên của CMA có thêm phần đệm nhiễu.
                steps = coast_steps(
                    temp, np.maximum(low, self.comfort[0]),
                    np.minimum(high, self.comfort[1]), self.gain[group],
                    self.coupling[group], load, mass, self.MASS_RATE,
                    self.BASE_MARGIN,
                )
            self.pulse_measurements[int(self.zone_ahu[group[0]])] = (
                group, low_load, steps,
            )
            return plan

    return LoggedPolicy


class Recorder:
    """Callback record của breakdown.run. Mỗi hàng ứng với một AHU-bước."""

    def __init__(self):
        self.rows = []

    def __call__(self, env, policy, stamp, action, info, response):
        from smart_buildings.smart_control.utils import conversion_utils

        del stamp
        if policy.stats.get("guarded_steps", 0):
            raise ValueError("Trace có bước dùng lệnh dự phòng.")
        if len(policy.pulse_measurements) != policy.na:
            raise ValueError("Trace thiếu nhóm phòng của AHU.")
        sim = env.building.simulator
        hvac = sim.hvac
        returns = sim._recirculation_temps(sim.building.get_zone_average_temps())
        start = conversion_utils.proto_to_pandas_timestamp(info.start_timestamp)
        end = conversion_utils.proto_to_pandas_timestamp(info.end_timestamp)
        outdoor = sim._weather_controller.get_current_temp(sim._current_timestamp)
        reward = env.reward_function
        electric_w = reward._sum_electricity_energy_rate(info)
        gas_w = reward._sum_natural_gas_energy_rate(info)
        e_carbon = reward._electricity_energy_cost.carbon(start, end, electric_w)
        observed_people = response.total_occupancy
        delivered = np.maximum(policy.applied[-1][2], 0.0)
        building_heat = float(delivered.sum())
        measured_blower = 0.0
        measured_cooling = 0.0
        for ahu_index, (group, low_load, steps) in policy.pulse_measurements.items():
            unit = hvac.vavs[policy.zones[group[0]]].air_handler
            fan = unit.compute_intake_fan_energy_rate() + unit.compute_exhaust_fan_energy_rate()
            cooling = abs(unit.compute_cooling_electrical_energy_rate(
                returns[unit.device_id()], outdoor,
            ))
            measured_blower += fan
            measured_cooling += cooling
            heat_share = float(delivered[group].sum()) / building_heat if building_heat else 0.0
            gas = max(gas_w, 0.0) * heat_share
            e_cost = response.electricity_energy_cost
            gas_cost = response.natural_gas_energy_cost
            g_carbon = response.carbon_emitted - e_carbon
            energy = self._allocate(
                response.normalized_energy_cost, fan + cooling, electric_w, gas,
                gas_w, e_cost, gas_cost,
            )
            carbon = self._allocate(
                response.normalized_carbon_emission, fan + cooling, electric_w, gas,
                gas_w, e_carbon, g_carbon,
            )
            fraction = steps / (1 + steps) if steps >= MIN_COAST else 0.0
            if policy.pulse_in_comfort and observed_people > 0.0:
                self.rows.append((
                    policy.k - 1, ahu_index, int(action["discrete_action"][ahu_index]),
                    low_load, fan, cooling, gas, energy, carbon, steps, fraction,
                ))
        ahu_info = info.air_handler_reward_infos.values()
        expected = (sum(a.blower_electrical_energy_rate for a in ahu_info),
                    sum(abs(a.air_conditioning_electrical_energy_rate) for a in ahu_info))
        if not np.allclose((measured_blower, measured_cooling), expected, rtol=1e-6, atol=0.05):
            raise ValueError("Tổng công suất theo AHU không khớp với dữ liệu tính điểm.")

    @staticmethod
    def _allocate(normalized, electricity, electric_total, gas, gas_total,
                  electric_weight, gas_weight):
        denominator = electric_weight + gas_weight
        if denominator <= 0:
            return 0.0
        electric_share = electricity / electric_total if electric_total > 0 else 0.0
        gas_share = gas / gas_total if gas_total > 0 else 0.0
        return 0.2 * normalized * (
            electric_share * electric_weight + gas_share * gas_weight
        ) / denominator

    def arrays(self):
        columns = ("step", "ahu", "run", "low_load", "fan_w", "cooling_w",
                   "gas_allocated_w", "energy", "carbon", "coast_steps",
                   "avoidable_fraction")
        trace = dict(zip(columns, np.asarray(self.rows).reshape(-1, len(columns)).T,
                         strict=True))
        eligible = (trace["run"] == 1) & (trace["low_load"] == 1)
        trace["ceiling_score"] = ((trace["energy"] + trace["carbon"])
                                  * trace["avoidable_fraction"] * eligible)
        return trace


def main():
    import argparse
    import hashlib
    import inspect
    from pathlib import Path
    import sys

    train_cases = ("fairbanks_8", "atlanta_1", "denver_6", "phoenix_4", "singapore_7")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", required=True, type=Path, help="Thư mục starter-kit nguồn.")
    parser.add_argument("--case", choices=(*train_cases, "minneapolis_2"), required=True)
    parser.add_argument("--output", required=True, type=Path, help="Trace NPZ của một ca.")
    args = parser.parse_args()
    from hvac.registry import ROOT, policy_type, source_sha

    starter = args.starter.resolve(strict=True)
    sys.path.insert(0, str(starter))
    from research.energy import breakdown
    from research.occupancy.make_dataset import memory_available

    source_hash = source_sha("v6")
    base = policy_type("v6")
    if base.__module__ != "hvac.policies.v6_preflush.policy":
        parser.error("Cần v6_preflush từ main.")
    if "record" not in inspect.signature(breakdown.run).parameters:
        parser.error("Cần breakdown.run có callback record từ T0.")
    if args.case == "minneapolis_2":
        config = (ROOT / "experiments/occupancy/p2/scenarios/building_0815"
                  / args.case / "config.gin")
    else:
        config = (starter / "smart_buildings/training_scenarios/building_train_8"
                  / args.case / "config.gin")

    with config.open("rb") as stream:
        config_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    output = args.output.resolve()
    if output.exists():
        with np.load(output, allow_pickle=False) as trace:
            if (str(trace["policy_sha256"]) != source_hash
                    or str(trace["config_sha256"]) != config_hash
                    or int(trace["steps"]) != 1440 or int(trace["seed"]) != 72001):
                parser.error("Trace đã tồn tại với provenance khác.")
        print(f"Dùng lại trace {output}.", flush=True)
        return
    if memory_available() < 4 * 1024**3:
        parser.error("Cần ít nhất 4 GiB RAM trống trước lượt mô phỏng.")

    recorder = Recorder()
    breakdown.STARTER = starter
    print(f"Đang đo {args.case}, 1.440 bước, seed 72001.", flush=True)
    data, meta = breakdown.run(config, 1440, 72001, instrument(base), record=recorder)
    ahu = recorder.arrays()
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **data, **meta, policy_sha256=source_hash,
                        config_sha256=config_hash, **{f"ahu_{k}": v for k, v in ahu.items()})
    tmp.replace(output)
    print(f"Đã lưu {output}, điểm nền {data['score'].mean():.8f}, "
          f"trần {ahu['ceiling_score'].sum() / data['score'].sum():.2%}.", flush=True)


if __name__ == "__main__":
    main()
