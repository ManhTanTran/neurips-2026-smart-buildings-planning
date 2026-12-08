# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
# Nguồn và giấy phép nằm trong hvac/policies/v0_baseline.
"""Chuyển đổi quan sát và lệnh, không phụ thuộc trạng thái policy."""

import math
import re

import numpy as np


def natural_key(text):
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", str(text))]


def decode_kelvin(value, info, default):
    value = float(value)
    if 150.0 < value < 450.0:
        return value
    mean = float(info.get("sample_mean", default))
    std = float(info.get("sample_std", math.sqrt(float(info.get("sample_variance", 1.0)))))
    value = value * std + mean
    return value if np.isfinite(value) and 150.0 < value < 450.0 else default


def encode_action(value, info, low, high):
    lo = float(info.get("min_native_value", low))
    hi = float(info.get("max_native_value", high))
    nlo = float(info.get("min_normalized_value", -1.0))
    nhi = float(info.get("max_normalized_value", 1.0))
    value = np.clip(value, lo, hi)
    return nlo + (value - lo) * (nhi - nlo) / max(hi - lo, 1e-9)


def decode_clock(obs, columns, fallback_hour):
    hour, day = fallback_hour, None
    if "hod_sin_000" in columns and "hod_cos_000" in columns:
        hour = (math.atan2(obs[columns["hod_sin_000"]], obs[columns["hod_cos_000"]]) % (2 * math.pi)) * 12 / math.pi
    if "dow_sin_000" in columns and "dow_cos_000" in columns:
        day = int(round((math.atan2(obs[columns["dow_sin_000"]], obs[columns["dow_cos_000"]])
                         % (2 * math.pi)) * 7 / (2 * math.pi))) % 7
    return hour, day

