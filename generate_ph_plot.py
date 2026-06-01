import numpy as np
import matplotlib.pyplot as plt
import config

# --- Data from config.py and combat.py ---
wez_range = config.AA_WEZ

known_points = {
    (0.1 * wez_range, config.IDLE_SPEED): 0.70,
    (0.1 * wez_range, config.SLOW_SPEED): 0.65,
    (0.1 * wez_range, config.TRANSIT_SPEED): 0.55,
    (0.1 * wez_range, config.STATION_SPEED): 0.45,
    (0.1 * wez_range, config.SPRINT_SPEED): 0.35,

    (0.5 * wez_range, config.IDLE_SPEED): 0.60,
    (0.5 * wez_range, config.SLOW_SPEED): 0.50,
    (0.5 * wez_range, config.TRANSIT_SPEED): 0.40,
    (0.5 * wez_range, config.STATION_SPEED): 0.30,
    (0.5 * wez_range, config.SPRINT_SPEED): 0.20,

    (1.0 * wez_range, config.IDLE_SPEED): 0.50,
    (1.0 * wez_range, config.SLOW_SPEED): 0.30,
    (1.0 * wez_range, config.TRANSIT_SPEED): 0.20,
    (1.0 * wez_range, config.STATION_SPEED): 0.10,
    (1.0 * wez_range, config.SPRINT_SPEED): 0.00,
}

grid_ranges = sorted(list(set(k[0] for k in known_points.keys())))
grid_speeds = sorted(list(set(k[1] for k in known_points.keys())))

# --- Exact Bilinear Logic from combat.py ---
def calc_ph(target_range, shooter_speed):
    if target_range > wez_range:
        return 0.0

    r = max(grid_ranges[0], min(grid_ranges[-1], target_range))
    s = max(grid_speeds[0], min(grid_speeds[-1], shooter_speed))

    r1, r2 = grid_ranges[0], grid_ranges[-1]
    for i in range(len(grid_ranges) - 1):
        if grid_ranges[i] <= r <= grid_ranges[i + 1]:
            r1, r2 = grid_ranges[i], grid_ranges[i + 1]
            break

    s1, s2 = grid_speeds[0], grid_speeds[-1]
    for i in range(len(grid_speeds) - 1):
        if grid_speeds[i] <= s <= grid_speeds[i + 1]:
            s1, s2 = grid_speeds[i], grid_speeds[i + 1]
            break

    r_ratio = (r - r1) / (r2 - r1) if r2 != r1 else 0.0
    s_ratio = (s - s1) / (s2 - s1) if s2 != s1 else 0.0

    p_r1 = known_points[(r1, s1)] * (1 - s_ratio) + known_points[(r1, s2)] * s_ratio
    p_r2 = known_points[(r2, s1)] * (1 - s_ratio) + known_points[(r2, s2)] * s_ratio
    prob = p_r1 * (1 - r_ratio) + p_r2 * r_ratio

    return max(0.0, min(1.0, prob))

# --- Generate the Grid ---
R = np.linspace(0, config.AA_WEZ, 250)
S = np.linspace(0, 32/1.944, 100)
R_grid, S_grid = np.meshgrid(R, S)
Z_grid = np.zeros_like(R_grid)

for i in range(R_grid.shape[0]):
    for j in range(R_grid.shape[1]):
        Z_grid[i, j] = calc_ph(R_grid[i, j], S_grid[i, j])

# --- Plotting ---
plt.style.use('seaborn-v0_8-whitegrid')
fig = plt.figure(figsize=(10, 7))
ax = fig.add_subplot(111, projection='3d')

# Plot the interpolated surface
surf = ax.plot_surface(R_grid, S_grid, Z_grid, cmap='viridis', edgecolor='none', alpha=0.8)

# Overlay the known sample points
r_scatter = [k[0] for k in known_points.keys()]
s_scatter = [k[1] for k in known_points.keys()]
z_scatter = [known_points[k] for k in known_points.keys()]
ax.scatter(r_scatter, s_scatter, z_scatter, color='red', s=50, edgecolors='black', label='Known Data Points')

# Formatting
ax.set_title('Bilinear Interpolation of Probability of Hit ($P_h$)', fontsize=14, pad=15)
ax.set_xlabel('Range to Target (m)', fontsize=12, labelpad=10)
ax.set_ylabel('Shooter Speed (m/s)', fontsize=12, labelpad=10)
ax.set_zlabel('Probability of Hit ($P_h$)', fontsize=12, labelpad=10)
ax.set_zlim(0, 1.0)
ax.view_init(elev=25, azim=125) # Optimized viewing angle

fig.colorbar(surf, ax=ax, shrink=0.5, aspect=10, label='$P_h$')
ax.legend(loc='upper right')

# Save for thesis
plt.savefig('ph_surface.png', dpi=300, bbox_inches='tight')
print(f"Generated File")
