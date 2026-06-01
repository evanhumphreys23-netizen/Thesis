# logistics.py
"""
Fleet Logistics and Fuel Model (Truth-Data Grounded)
-----------------------------------------------------
Calculates fuel consumption (kg/s) based directly on manufacturer truth data
for the Saronic Corsair (24ft USV).

The mathematical model utilizes a hybrid regime framework:
1. Cubic Displacement (0 to 16 kts): Standard v^3 slope from idle to the half plane.
2. Linear Recovery (16 to 22 kts): PWLA mapping the half plane penalty to optimal cruise.
3. Linear Sprint (22+ kts): Linear extrapolation of fuel flow at high speeds.
"""

import config


def calculate_burn_rate(speed_ms):
    """
    Returns the instantaneous fuel burn rate (kg/s) for a given speed (m/s).
    """
    v = max(0.0, speed_ms)

    # 1. Idle Boundary (Guarantees zero-speed burn rate is accurate)
    if v == 0.0:
        return config.BURN_KGS_IDLE

    # 2. Cubic Regime: Idle up to the Semi-Displacement Plane (0 - 16 kts)
    # Equation: F(v) = F_idle + (k * v^3)
    if v <= config.HUMP_SPEED_MS:
        # Dynamically calculate the drag coefficient 'k' so the curve perfectly
        # connects the Idle node to the Half plane node.
        k = (config.BURN_KGS_HALF_PLANE - config.BURN_KGS_IDLE) / (config.HUMP_SPEED_MS ** 3)
        return config.BURN_KGS_IDLE + (k * (v ** 3))

    # 3. PWLA Regime: Half Plane to Planing Cruise (16 - 22 kts)
    if v <= config.CRUISE_SPEED_MS:
        slope = (config.BURN_KGS_CRUISE - config.BURN_KGS_HALF_PLANE) / \
                (config.CRUISE_SPEED_MS - config.HUMP_SPEED_MS)
        return config.BURN_KGS_HALF_PLANE + slope * (v - config.HUMP_SPEED_MS)

    # 4. PWLA Regime: Planing Sprint (22+ kts)
    # Linear extrapolation past cruise speed based on manufacturer specs.
    slope = (config.BURN_KGS_SPRINT - config.BURN_KGS_CRUISE) / \
            (config.SPRINT_SPEED_MS - config.CRUISE_SPEED_MS)
    return config.BURN_KGS_CRUISE + slope * (v - config.CRUISE_SPEED_MS)
