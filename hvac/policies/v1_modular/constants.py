# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
# Nguồn và giấy phép nằm trong hvac/policies/v0_baseline.
"""Hằng số và tham số của HBD nguyên bản."""

import numpy as np


class HbdConstants:
    # --- plant constants published in the simulator source ---
    AIR_WK = 1.2 * 1006.0            # W/K per m3/s of air
    COIL_WK = 4180.0 * 1000.0 * 0.108 / 3600.0   # W/K of water per unit valve at 1 bar
    DISCHARGE_LIMIT = 308.15         # K, hottest air a VAV box may discharge
    DESIGN_PRESSURE = 2000.0         # Pa at which a full damper gives rated flow
    PRESSURE_FLOOR = 200.0
    DAMPER_FLOOR = 0.10
    RECIRCULATION_CAP = 0.70
    FAN_EFFICIENCY = 0.90
    COOLING_COP = 3.5
    STEP_SECONDS = 300.0
    PERSON_W = 70.0

    # --- tuning ---
    ELECTRIC_WEIGHT = 1.9            # one W of electricity costs about 1.9 W of gas in reward
    COMFORT_W_PER_K = 30000.0        # reward value of one zone-kelvin outside the band
    ZONE_J_PER_M2K = 3620.0          # room air heat capacity per m2 of floor (3 m ceiling)
    MASS_W_PER_M2K = 8.0             # coupling of room air to slab, furnishings and partitions
    MASS_RATE = 0.022                # share of the air-to-mass gap the mass closes per step
    GAIN_STEP_W_PER_M2 = 8.0         # schedule-driven internal gain step at mode changes
    BASE_MARGIN = 0.06
    MARGIN_SIGMA = 2.5
    MAX_MARGIN = 0.50
    DISTURBANCE_RATE = 0.50
    GAIN_RATE = 0.04
    SETBACK_COLD = 12.0
    SETBACK_WARM = 10.0
    HOT_WATER_ACTIVE = 332.0
    HOT_WATER_IDLE = 310.0
    HOT_WATER_BOOST = 350.0
    EMPTY_CONFIRM_HOURS = 1.0
    LEAD_BASE_HOURS = 0.20
    LEAD_HOURS_PER_K = 0.11
    LEAD_MIN_HOURS = 0.5
    LEAD_MAX_HOURS = 3.0

    PRESSURES = np.array([200.0, 260.0, 340.0, 450.0, 600.0, 800.0, 1100.0, 1500.0, 2000.0])
    SETPOINTS = np.array([285.0, 286.5, 288.0, 290.0, 292.0, 294.0, 296.0, 298.0, 301.0, 305.0])
    RECIRCULATIONS = np.array([0.70, 0.50, 0.25, 0.0])

    # --- occupancy sensing ---
    OCC_ENABLED = True
    OCC_ONE = (0.62, 1.50)
    OCC_TWO_TOLERANCE = 0.42
    OCC_GRAY = 0.45
    OCC_MAX_SPREAD = 0.30
    OCC_MIN_SAMPLES = 8
    OCC_SIGNATURE_RANGE = (0.3, 3.0)
    OCC_RELEASE_COLD = 3.0
    OCC_RELEASE_WARM = 10.0


    # Mặc định và giới hạn vật lý của thiết bị, cảm biến và mô hình zone.
    STEPS_PER_HOUR = 12.0
    MORNING_START_HOUR = 6
    EVENING_START_HOUR = 19
    DEFAULT_OUTSIDE_K = 290.0
    DEFAULT_WATER_K = 330.0
    DEFAULT_ZONE_K = 295.0
    DEFAULT_MAX_FLOW = 2.0
    DEFAULT_FLOOR_AREA = 120.0
    MIN_FLOOR_AREA = 4.0
    MAP_CELL_AREA = 0.04
    MAX_MAP_CELLS = 6_000_000
    INITIAL_NOISE_K = 0.03
    INITIAL_FLOW = 0.1
    FLOW_HISTORY_FLOOR = 1e-3
    SUPPLY_MIN_K = 285.0
    SUPPLY_MAX_K = 305.0
    PUMP_MAX_BAR = 20.0
    PUMP_HEADROOM = 1.03
    PUMP_MIN_COIL_W = 1.0
    WATER_MIN_K = 310.0
    WATER_MAX_K = 350.0
    BOOST_PRESSURE_BAR = 9.0
    BOOST_STEPS = 36
    WATER_COOLDOWN_STEPS = 24
    DELAY_ESTIMATE_LIMIT_K = 6.0
    APPLIED_HISTORY_STEPS = 4

    # Ngưỡng của bộ quan sát nhiệt, lịch và phát hiện phòng trống.
    INNOVATION_LIMIT_K = 3.0
    NOISE_PREVIOUS_WEIGHT = 0.95
    NOISE_NEW_WEIGHT = 0.05
    NOISE_ERROR_CAP_K = 1.0
    MODE_LEARN_RATE = 0.5
    MODE_GAIN_CAP_W_PER_M2 = 40.0
    GAIN_REGULARIZATION_W = 400.0
    GAIN_RATIO_MIN = 0.35
    GAIN_RATIO_MAX = 3.0
    OCC_MIN_GROUP = 4
    OCC_MIN_ZONES = 3
    OCC_SIGNATURE_SPREAD_FACTOR = 8.0
    OCC_SIGNATURE_SEPARATION = 3.0
    OCC_SAMPLE_CAP = 400
    OCC_MAD_SCALE = 1.4826
    MORNING_CHECK_HOURS = 0.5
    MORNING_LATE_K = 0.25
    LEAD_INCREASE = 1.3
    LEAD_DECREASE = 0.96
    LEAD_SCALE_MIN = 0.5
    LEAD_SCALE_MAX = 4.0
    PREHEAT_RESERVE_STEPS = 3.0
    HEATING_SPAN_MIN_K = 0.5
    COOLING_SPAN_MIN_K = 0.3

