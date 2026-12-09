"""Hai pilot độc lập. Chạy từ gốc repo bằng python -m research.energy.pilot_sat_and_cold_stop."""

import json
from hashlib import sha256

import numpy as np
from threadpoolctl import threadpool_limits

from research.energy import breakdown
from research.energy.run_coil_hot_water_pilot import notebook_policy

SUBMISSION = breakdown.ROOT / "kaggle_submission"
BASE = SUBMISSION / "energy-hbd-cma.ipynb"
BASE_SHA = "46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b"
from research.submission.validate_notebook import install_inference_server_stub


class IntermediateSupply:
    def __init__(self, *args):
        super().__init__(*args)
        middle = (self.SETPOINTS[1:] + self.SETPOINTS[:-1]) / 2
        extra = np.meshgrid(self.PRESSURES, middle, self.RECIRCULATIONS, indexing="ij")
        # Giữ các ứng viên cũ ở đầu mảng để chúng thắng khi chi phí bằng nhau.
        self.grid_p, self.grid_s, self.grid_r = (
            np.concatenate((old, new.ravel()))
            for old, new in zip((self.grid_p, self.grid_s, self.grid_r), extra, strict=True)
        )
        self.midpoints = middle
        self.changed_plans = 0

    def _dispatch(self, *args):
        plan = super()._dispatch(*args)
        self.changed_plans += int(plan["run"] and np.any(plan["setpoint"] == self.midpoints))
        return plan


class AnticipateColdRoom:
    def reset(self):
        super().reset()
        self.last_zone_reading = None
        self.changed_plans = 0

    def _targets(self, *args):
        targets = super()._targets(*args)
        self.zone_trend = (np.minimum(0., self.seen - self.last_zone_reading)
                           if self.last_zone_reading is not None else np.zeros_like(self.seen))
        self.last_zone_reading = self.seen.copy()
        return targets

    def _outside_air_plan(self, group, *args):
        plan = super()._outside_air_plan(group, *args)
        if plan is not None:
            projected = self.seen[group] + 3 * self.zone_trend[group]
            if np.any(projected <= self.comfort[0] + self.COLD_BUFFER_K):
                self.changed_plans += 1
                return None
        return plan


def main():
    install_inference_server_stub()
    preflush = SUBMISSION / "v6_rule.ipynb"
    for path, expected in [(BASE, BASE_SHA), (preflush, "e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b")]:
        assert sha256(path.read_bytes()).hexdigest() == expected
    base = notebook_policy(BASE)
    rule = notebook_policy(preflush)

    class SupplyPolicy(IntermediateSupply, base):
        pass

    class StopPolicy(AnticipateColdRoom, rule):
        pass

    output = breakdown.ROOT / "experiments/energy/sat-and-cold-stop"
    output.mkdir(parents=True, exist_ok=True)
    for test, cases, baseline, candidate in [
        ("sat", ["atlanta_1", "denver_6", "phoenix_4"], base, SupplyPolicy),
        ("stop", ["denver_6", "phoenix_4"], rule, StopPolicy),
    ]:
        for case in cases:
            rows = []
            config = breakdown.STARTER / "smart_buildings/training_scenarios/building_train_8" / case / "config.gin"
            for cls in (baseline, candidate):
                def collect(env, policy, step):
                    if step == 863:
                        counts.append(getattr(policy, "changed_plans", 0))

                counts = []
                data, meta = breakdown.run(config, 864, 72001, cls, collect)
                row = {name: float(data[name].mean()) for name in ("score", "comfort", "energy", "carbon")}
                row.update({name + "_kwh": float(data[name].sum() / 12000)
                            for name in ("fan_w", "cooling_w", "gas_w")})
                row.update({k: meta[k] for k in ("initial_sha", "occupancy_sha", "action_sha", "seconds")})
                row["changed_plans"] = counts[0]
                rows.append(row)
            assert all(rows[0][k] == rows[1][k] for k in ("initial_sha", "occupancy_sha"))
            (output / f"{test}-{case}.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
            print(f"Đã chấm {test} / {case}: {rows[0]['score']:.8f} → {rows[1]['score']:.8f}", flush=True)


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
