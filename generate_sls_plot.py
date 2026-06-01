import numpy as np
import matplotlib.pyplot as plt

# 1. Generate Mathematical Data (Simulating an approaching target)
t = np.linspace(0, 10, 1000)
# Custom function: increasing baseline + oscillating probability
p_hit = 0.3 + 0.5 * (1 - np.exp(-t / 4)) + 0.2 * np.sin(2.5 * t - 1.0)
p_hit = np.clip(p_hit, 0.0, 1.0)
dp_dt = np.gradient(p_hit, t)

# 2. TRADES Controller Logic (combat.py)
threshold = 0.5
cooldown = 2.0
last_shot_time = -999.0

shot_times = []
shot_phs = []

for i in range(1, len(t)):
    # Local max check: derivative crosses from positive to zero/negative
    is_local_max = dp_dt[i - 1] > 0 and dp_dt[i] <= 0

    # Authorize fire ONLY if local max, above threshold, and cooldown ended
    if is_local_max and p_hit[i] >= threshold and (t[i] - last_shot_time >= cooldown):
        shot_times.append(t[i])
        shot_phs.append(p_hit[i])
        last_shot_time = t[i]

        if len(shot_times) == 2:  # We only need to show the first two shots
            break

# 3. Plotting and Aesthetics
plt.style.use('seaborn-v0_8-whitegrid')
fig, ax = plt.subplots(figsize=(12, 6))

# Plot the main Ph curve and Threshold
ax.plot(t, p_hit, lw=2.5, color='#1f77b4', label='$P_h$ Curve')
ax.axhline(threshold, color='black', lw=2, linestyle='--', label=f'Shooting Threshold ($P_h$ = {threshold})')

# Annotate 1st Shot
if len(shot_times) > 0:
    t1, p1 = shot_times[0], shot_phs[0]
    ax.scatter(t1, p1, color='red', s=120, zorder=5, edgecolors='black')
    ax.annotate('1st Shot Fired\n($\\frac{dP_h}{dt} \\leq 0$ & $P_h \\geq 0.5$)',
                xy=(t1, p1), xytext=(t1 - 1.5, p1 + 0.15),
                arrowprops=dict(facecolor='red', shrink=0.05, width=2, headwidth=8),
                fontsize=12, fontweight='bold', color='red', ha='center')

    # Cooldown window
    ax.axvspan(t1, t1 + cooldown, color='gray', alpha=0.2, label=f'Impact Assessment ({cooldown}s Cooldown)')
    ax.text(t1 + cooldown / 2, 0.3, f'{cooldown}s\nCooldown', ha='center', va='center', fontsize=11, color='#333333',
            fontweight='bold')
    ax.axvline(t1 + cooldown, color='gray', linestyle=':', lw=2)

# Annotate 2nd Shot
if len(shot_times) > 1:
    t2, p2 = shot_times[1], shot_phs[1]
    ax.scatter(t2, p2, color='red', s=120, zorder=5, edgecolors='black')
    ax.annotate('2nd Shot Fired\n(Cooldown Ended & $\\frac{dP_h}{dt} \\leq 0$)',
                xy=(t2, p2), xytext=(t2 + 1.5, p2 + 0.15),
                arrowprops=dict(facecolor='red', shrink=0.05, width=2, headwidth=8),
                fontsize=12, fontweight='bold', color='red', ha='center')

# Formatting
ax.set_title('TRADES Optimal Weapon Release Logic (Shoot-Look-Shoot)', fontsize=16, fontweight='bold', pad=15)
ax.set_xlabel('Engagement Time ($t$, seconds)', fontsize=14)
ax.set_ylabel('Probability of Hit ($P_h$)', fontsize=14)
ax.set_xlim(0, 10)
ax.set_ylim(0, 1.05)
ax.legend(loc='lower right', fontsize=12, frameon=True, framealpha=0.9, edgecolor='black')

plt.tight_layout()
plt.savefig('optimal_release_logic.png', dpi=300)