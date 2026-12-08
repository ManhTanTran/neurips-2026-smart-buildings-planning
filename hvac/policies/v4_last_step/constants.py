# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
"""Giới hạn nhiệt và dung sai đồng hồ của bước cuối ca."""


class LastStepConstants:
    MIN_ZONE_K = 273.15
    CLOCK_TOLERANCE_HOURS = 1e-5
