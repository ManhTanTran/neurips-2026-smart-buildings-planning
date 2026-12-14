"""Đối chiếu R0 đóng gói với Phase 5 trên cùng chuỗi cảm biến và lệnh đã áp dụng."""

import ast
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from research.energy.preflush_r0_package import ROOT, reference, reference_bytes


SOURCES = ("research/features/geometry.py", "research/baselines/hbd_policy.py",
           "research/policies/hbd_rls_policy.py", "research/policies/hbd_aligned_policy.py",
           "research/value/features.py", "research/value/models.py", "research/policies/hbd_value_policy.py")


def reference_policy(meta, spec):
    fields = {}
    for path in SOURCES:
        fields["__file__"] = str(ROOT / path)
        tree = ast.parse(reference(path))
        tree.body = [node for node in tree.body
                     if not (isinstance(node, ast.ImportFrom) and node.module.startswith("research."))]
        exec(compile(tree, str(path), "exec"), fields)
    with TemporaryDirectory() as temp:
        for name in ("geometry_prior_v1.json", "value_model_v1.json"):
            (Path(temp) / name).write_bytes(reference_bytes(f"research/models/{name}"))

        class Reference(fields["HBDValueDeployPolicy"]):
            PRIOR_PATH = Path(temp) / "geometry_prior_v1.json"
            VALUE_MODEL_PATH = Path(temp) / "value_model_v1.json"

        policy = Reference(meta, spec)
    feature_function = fields["build_zone_value_features"]

    def record(**kwargs):
        policy.recorded_x = feature_function(**kwargs)
        return policy.recorded_x

    fields["build_zone_value_features"] = record
    return policy


class R0Parity:
    def __init__(self, meta, spec):
        self.reference = reference_policy(meta, spec)
        self.steps = 0
        self.max_error = {"features": 0.0, "value": 0.0, "lambda": 0.0}

    def before(self, candidate, obs):
        obs = np.asarray(obs, dtype=float).reshape(-1)
        ref = self.reference
        ref.k = candidate.k
        ref.applied = candidate.applied.copy()
        ref._step_oat_z = ref._outside_per_zone(obs)
        ref._step_oat_stats = ref._oat_tracker.update(float(ref._step_oat_z.mean()))
        ref._current_outside = ref._step_oat_z
        raw_count = float(obs[ref.count_col]) if ref.count_col is not None and not ref.sense_dead else 0.0
        ref._current_occ = raw_count if np.isfinite(raw_count) and raw_count >= 0 else 0.0
        reading = ref._zone_temperatures(obs)
        ref._observe(reading)
        ref._sense(obs)
        self.estimate = reading
        if ref.applied:
            record = ref.applied[-1]
            self.estimate = np.clip(ref._step_model(reading, record, ref._mode_load(record[3])),
                                    reading - 6.0, reading + 6.0)

    def after(self, candidate, obs):
        ref = self.reference
        if candidate.r0_features is not None:
            hour, day = ref._clock(obs)
            now = bool(obs[ref.now_col] > 0.5)
            ref._step_elec_weight = ref._compute_step_cost_weights(hour, day, now)[0]
            ref._update_shadow_prices(self.estimate, hour, day, now)
            val, lam = ref.value_model.predict_value_and_lambda(ref.recorded_x)
            for actual, expected in zip(candidate.r0_predictions,
                                        ref.value_model.predict_value_and_lambda(candidate.r0_features), strict=True):
                np.testing.assert_array_equal(actual, expected)
            pairs = {"features": (candidate.r0_features, ref.recorded_x),
                     "value": (candidate.r0_predictions[0], val), "lambda": (candidate.r0_predictions[1], lam)}
            for key, (actual, expected) in pairs.items():
                self.max_error[key] = max(self.max_error[key], float(np.max(np.abs(actual - expected))))
                np.testing.assert_allclose(actual, expected, rtol=1.e-12,
                                           atol=1.e-10 if key == "features" else 1.e-8, err_msg=key)
            self.steps += 1
        ref.applied_ctx.append((ref._step_oat_z, ref._current_occ))
        if len(ref.applied_ctx) > 4:
            del ref.applied_ctx[0]
