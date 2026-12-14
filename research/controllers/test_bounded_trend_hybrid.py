import numpy as np
import pytest
from smart_buildings.baselines.hybrid_policy_test import _fixture

from bounded_trend_hybrid import BoundedTrendHybridPolicy, causal_prediction


def test_slope_handles_constant_noise_and_outlier():
    assert causal_prediction(295, None, 0) == (295, 0)
    assert causal_prediction(295.01, 295, 0) == (295.01, 0)
    assert causal_prediction(296.1, 295, .15) == (296.1, 0)
    prediction, slope = causal_prediction(295.8, 295, .15)
    assert slope == pytest.approx(.15)
    assert prediction == pytest.approx(296.25)


def test_observation_history_is_zone_local_and_cleared_on_reset():
    metadata, spec, first = _fixture((295.6, 295.2), comfort_mode_soon=1)
    _, _, later = _fixture((295.94, 295.2), comfort_mode_soon=1)
    candidate = BoundedTrendHybridPolicy(metadata, spec)
    candidate.get_action(first)
    candidate.get_action(later)
    assert candidate._filtered_slope["VAV_1"] > 0
    assert candidate._filtered_slope["VAV_2"] == 0
    assert candidate.trend_active_steps == 1
    candidate.reset()
    assert candidate._trend_previous == candidate._filtered_slope == {}
    current = candidate.get_action(later)
    assert candidate.trend_active_steps == 0
    assert np.isfinite(current["continuous_action"]).all()
