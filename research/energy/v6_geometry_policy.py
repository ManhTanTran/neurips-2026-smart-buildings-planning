"""Ghép bộ quan sát Phase 3 vào policy v6 Rule đã nộp."""

import ast
import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType
from typing import Any

import numpy as np

from research.energy.run_coil_hot_water_pilot import ROOT, notebook_policy


THERMAL_STATE = ("gain0", "gain", "coupling", "load", "mode_step", "mass", "seen",
                 "noise", "innovation", "sensitivity")


def phase3_source(commit, relative_path):
    return subprocess.check_output(["git", "show", f"{commit}:{relative_path}"], cwd=ROOT)


def phase3_observer(commit):
    """Nạp các định nghĩa nguyên bản từ commit Phase 3 đã ghim."""
    geometry = ModuleType("_v6_phase3_geometry")
    sys.modules[geometry.__name__] = geometry
    path = "research/features/geometry.py"
    exec(compile(phase3_source(commit, path), path, "exec"), vars(geometry))

    path = "research/policies/hbd_rls_policy.py"
    symbols = {"_eval_rf_trees", "GeometryPriorModel", "AdaptiveRLSObserver"}
    tree = ast.parse(phase3_source(commit, path), filename=path)
    tree.body = [node for node in tree.body if getattr(node, "name", None) in symbols]
    scope = {"np": np, "Any": Any, "Path": Path, "json": json,
             "BuildingGeometry": geometry.BuildingGeometry}
    exec(compile(tree, path, "exec"), scope)
    return geometry.extract_building_geometry, scope["AdaptiveRLSObserver"], scope["GeometryPriorModel"]


def candidate_factory(base, components, *, treatment_steps, prior=None, enabled=True,
                      nominal_in_comfort=False):
    geometry_for, observer_type, prior_type = components
    hbd = next(cls for cls in base.__mro__ if cls.__name__ == "HeatBalanceDispatchPolicy")

    class ThermalObserver(hbd):
        def __init__(self, meta, spec):
            self.rls_active = False
            super().__init__(meta, spec)
            geometry = geometry_for(meta)
            if (geometry.used_fallback or geometry.zones != self.zones
                    or not np.array_equal(geometry.zone_ahu, self.zone_ahu)):
                raise ValueError("Metadata hình học thiếu hoặc sai thứ tự phòng/AHU.")
            if nominal_in_comfort and self.now_col is None:
                raise ValueError("Cần cờ giờ tiện nghi công khai để chuyển bộ điều khiển.")
            self.geometry = geometry
            self.prior_predictions = prior_type(prior).predict(geometry) if prior is not None else None
            self.nominal = base(meta, spec) if enabled else None
            self.reset()

        def reset(self):
            super().reset()
            self.context = []
            self.used_rls = False
            self.rls_active = enabled and hasattr(self, "geometry")
            if self.rls_active:
                geom = self.geometry
                self.observer = observer_type(geom.area_m2, geom.ext_wall_length_m,
                                              geom.int_wall_length_m, geom.neighbor_weights,
                                              self.prior_predictions)
                self.nominal.reset()
                self._sync_observer()

        def _sync_observer(self):
            for name in ("gain0", "gain", "load", "mode_step", "mass", "seen", "noise"):
                setattr(self, name, getattr(self.observer, name))
            self.coupling = self.observer.total_tie()

        def _observe(self, reading):
            if not self.rls_active:
                return super()._observe(reading)
            if len(self.applied) < 2:
                self.innovation, self.sensitivity = self.observer.observe(
                    reading, np.zeros(self.nz), reading, np.zeros(self.nz), True, reading, False)
            else:
                conductance, supply, coil, mode, _ = self.applied[-2]
                outside, occupancy = self.context[-2]
                changed = len(self.applied) >= 3 and self.applied[-3][3] != mode
                self.innovation, self.sensitivity = self.observer.observe(
                    reading, conductance, supply, coil, mode, outside, changed, occupancy)
            self._sync_observer()

        def _step_model(self, temperature, record, load):
            if not self.rls_active:
                return super()._step_model(temperature, record, load)
            outside, _ = self.context[-1]
            return self.observer.predict_step(temperature, *record[:3], load, self.mass, outside)

        def _targets(self, obs, estimate, hour, day):
            self.dispatch_temperature = estimate
            return super()._targets(obs, estimate, hour, day)

        def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
            if self.rls_active:
                u_ext, _, u_int = self.observer.conductances()
                neighbors = self.geometry.neighbor_weights[group] @ self.dispatch_temperature
                # Giữ đường tối ưu CMA. Đổi hạng truyền nhiệt thành tải tương đương.
                load = load + u_ext[group] * (outside - mass) + u_int[group] * (neighbors - mass)
            return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)

        def _decide(self, obs):
            if self.rls_active and self.k == treatment_steps:
                self._load_nominal_observer()
                self.rls_active = False
            self.used_rls = False
            if not self.rls_active:
                return super()._decide(obs)

            values = np.asarray(obs, dtype=float).reshape(-1)
            reading = self._zone_temperatures(values)
            outside = np.array([self._kelvin(values[i], "outside_air_temperature_sensor", 290.)
                                if i is not None else 290. for i in self.outside_col])[self.zone_ahu]
            count = float(values[self.count_col]) if self.count_col is not None and not self.sense_dead else 0.
            if nominal_in_comfort and values[self.now_col] > 0.5:
                action = self._decide_nominal(values, reading)
            else:
                action = self._decide_rls(values, reading)
                self.used_rls = True
            self.context.append((outside, count if np.isfinite(count) and count >= 0. else 0.))
            self.context = self.context[-4:]
            return action

        def _load_nominal_observer(self):
            for name in THERMAL_STATE:
                setattr(self, name, getattr(self.nominal, name))
            # Bản gốc dùng nhiệt khối lưu trong record khi cập nhật gain.
            self.applied = self.nominal.applied

        def _decide_nominal(self, values, reading):
            # RLS cập nhật ngầm từ lệnh thực quá khứ rồi nhường toàn bộ quyết định cho v6.
            self._observe(reading)
            rls_applied = self.applied
            self._load_nominal_observer()
            self.rls_active = False
            try:
                action = self._choose_nominal_action(values)
                for name in THERMAL_STATE:
                    setattr(self.nominal, name, getattr(self, name))
                self.nominal.applied = self.applied
                rls_applied = (rls_applied + [self.applied[-1]])[-4:]
            finally:
                self.rls_active = True
                self._sync_observer()
                self.applied = rls_applied
            return action

        def _choose_nominal_action(self, values):
            return super()._decide(values)

        def _decide_rls(self, values, reading):
            # Cùng cảm biến và lệnh thực, với quỹ đạo nhiệt khối của bộ quan sát gốc.
            nominal = self.nominal
            nominal._observe(reading)
            estimate = reading
            if nominal.applied:
                previous = nominal.applied[-1]
                estimate = nominal._step_model(reading, previous, nominal._mode_load(previous[3]))
                estimate = np.clip(estimate, reading - 6., reading + 6.)
            mass = nominal.mass + nominal.MASS_RATE * (estimate - nominal.mass)

            action = super()._decide(values)
            nominal.applied = (nominal.applied + [(*self.applied[-1][:4], mass)])[-4:]
            return action

    class Candidate(base, ThermalObserver):
        pass

    if Candidate.__mro__.index(ThermalObserver) != Candidate.__mro__.index(hbd) - 1:
        raise ValueError("Bộ quan sát phải ghép sau v6 preflush và chốt áp suất Phoenix.")
    return Candidate


def load_baseline(local, submitted, protocol):
    import hashlib

    def load(path, sha):
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != protocol["baseline"][sha]:
            raise ValueError(f"Notebook không khớp SHA-256 · {path.name}")
        return [(cell["cell_type"], "".join(cell["source"])) for cell in json.loads(content)["cells"]]

    if load(local, "local_sha256") != load(submitted, "downloaded_sha256"):
        raise ValueError("Các ô notebook Version 2 không khớp.")
    return notebook_policy(local), notebook_policy(submitted)
