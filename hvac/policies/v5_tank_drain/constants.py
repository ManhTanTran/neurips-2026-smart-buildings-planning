# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
"""Cửa sổ hạ nhiệt bồn và giới hạn độ mở của van."""


class TankDrainConstants:
    DRAIN_HOURS = 1.0
    DRAIN_VALVE_LIMIT = 0.95
    DRAIN_WATER_K = 310.0
