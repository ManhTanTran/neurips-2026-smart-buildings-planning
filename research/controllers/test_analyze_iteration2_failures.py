import numpy as np
import pytest

from analyze_iteration2_failures import check_timestamps, degree_hours, startup_mask


def test_timestamp_format_can_differ_but_clock_must_match():
    a = ["2023-03-26T06:05:00", "2023-03-26T06:10:00"]
    b = ["2023-03-26 06:05:00", "2023-03-26 06:10:00"]
    assert len(check_timestamps(a, b)) == 2
    with pytest.raises(ValueError, match="không khớp"):
        check_timestamps(a, b[::-1])
    with pytest.raises(ValueError, match="trùng"):
        check_timestamps(a[:1] * 2)


def test_degree_hours_separates_cold_hot_and_band():
    cold, hot = degree_hours(np.array([[291.0, 295.0, 300.0]]), [294.0], [297.0])
    np.testing.assert_allclose(cold, [[0.25, 0, 0]])
    np.testing.assert_allclose(hot, [[0, 0, 0.25]])


def test_startup_requires_an_observed_transition():
    comfort = np.array([True, True, False, True, True, True, False])
    assert startup_mask(comfort, horizon=2).tolist() == [
        False, False, False, True, True, False, False
    ]
