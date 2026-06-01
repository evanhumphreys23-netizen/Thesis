import numpy as np
import matplotlib.pyplot as plt
import config


def calculate_burn_rate(speed_ms):
    """
    Returns the instantaneous fuel burn rate (kg/s) for a given speed (m/s).
    """
    v = max(0.0, speed_ms)

    if v == 0.0:
        return config.BURN_KGS_IDLE

    if v <= config.HUMP_SPEED_MS:
        k = (config.BURN_KGS_HALF_PLANE - config.BURN_KGS_IDLE) / (config.HUMP_SPEED_MS ** 3)
        return config.BURN_KGS_IDLE + (k * (v ** 3))

    if v <= config.CRUISE_SPEED_MS:
        slope = (config.BURN_KGS_CRUISE - config.BURN_KGS_HALF_PLANE) / \
                (config.CRUISE_SPEED_MS - config.HUMP_SPEED_MS)
        return config.BURN_KGS_HALF_PLANE + slope * (v - config.HUMP_SPEED_MS)

    slope = (config.BURN_KGS_SPRINT - config.BURN_KGS_CRUISE) / \
            (config.SPRINT_SPEED_MS - config.CRUISE_SPEED_MS)
    return config.BURN_KGS_CRUISE + slope * (v - config.CRUISE_SPEED_MS)

# ==========================================
# THESIS FORMATTING BASELINE
# ==========================================
plt.rcParams.update({
    'font.size': 14,
    'axes.labelsize': 14,
    'xtick.labelsize': 14,
    'ytick.labelsize': 14,
    'legend.fontsize': 12
})

# Generate speed array (0 to slightly above Sprint speed, in m/s)
# Assuming a max plot speed of around 35 knots for visual headroom
max_speed_ms = 35 * 0.514444
speeds_ms = np.linspace(0, max_speed_ms, 500)
burn_rates = [calculate_burn_rate(v) for v in speeds_ms]

fig, ax1 = plt.subplots(figsize=(10, 6))

# Plot the primary fuel curve
ax1.plot(speeds_ms, burn_rates, 'k-', linewidth=3, label='Instantaneous Fuel Flow')

# Setup Primary X-Axis (m/s) and Y-Axis
ax1.set_xlabel('Speed (m/s)', fontweight='bold', labelpad=10)
ax1.set_ylabel('Fuel Burn Rate (kg/s)', fontweight='bold', labelpad=10)
ax1.set_xlim(0, max_speed_ms)
ax1.grid(True, linestyle='--', alpha=0.6)

# Setup Secondary X-Axis (Knots)
ms_to_kts = 1.94384
ax2 = ax1.twiny()
ax2.set_xlim(ax1.get_xlim()[0] * ms_to_kts, ax1.get_xlim()[1] * ms_to_kts)
ax2.set_xlabel('Speed (knots)', fontweight='bold', labelpad=10)

# ==========================================
# HYDRODYNAMIC REGIME SHADING
# ==========================================
ax1.axvspan(0, config.HUMP_SPEED_MS, color='indianred', alpha=0.15,
            label='Semi-Displacement')
ax1.axvspan(config.HUMP_SPEED_MS, config.CRUISE_SPEED_MS, color='gold', alpha=0.15,
            label='Transition to Plane')
ax1.axvspan(config.CRUISE_SPEED_MS, max_speed_ms, color='steelblue', alpha=0.15,
            label='Full Planing')

# Compile legend from ax1 elements
lines, labels = ax1.get_legend_handles_labels()
ax1.legend(lines, labels, loc='upper left', framealpha=0.9, edgecolor='black')

# Save and export (No Title per department policy)
plt.tight_layout()
plt.savefig('Hydrodynamic_Fuel_Curve.png', dpi=300)
plt.close()
