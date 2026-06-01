import math
import numpy as np
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider
import matplotlib.patches as patches
import config

matplotlib.use('TkAgg')


def launch_scrubber(logger_data, header, waypoints, hostiles, intercept_log=None,
                    wez_radius=config.TARGET_WEZ, wez_fov=config.WEZ_FOV_DEG, usv_wez=config.AA_WEZ,
                    usv_los=config.LOS_RANGE, activation_wez=config.INTERCEPT_ACTIVATION_DIST,
                    is_shooting_scenario=True):
    """
    Launches an interactive Eagle Eye viewer with full tactical telemetry.
    """
    df = pd.DataFrame(logger_data, columns=header)
    max_time = df['Time'].max()

    # Pre-calculate kill time if a hit occurred
    aa_df = df[df['USV_ID'] == 4]
    kill_events = aa_df[aa_df['AA_Target_Hit'] == 1]
    t_kill = kill_events['Time'].min() if not kill_events.empty else float('inf')

    # 1. Set up the Figure
    fig, ax = plt.subplots(figsize=(12, 9))
    plt.subplots_adjust(bottom=0.20)
    ax.set_xlabel('X Position (meters)', fontweight='bold')
    ax.set_ylabel('Y Position (meters)', fontweight='bold')
    # ax.set_title('Eagle Eye Tactical Telemetry', fontsize=16, fontweight='bold')
    ax.grid(True, linestyle='--', alpha=0.6)
    ax.set_aspect('equal')

    # 2. Draw Static Route
    wx = [wp[0] for wp in waypoints]
    wy = [wp[1] for wp in waypoints]
    ax.plot(wx, wy, color='black', linestyle='--', linewidth=2, label='Planned Route', alpha=0.6)
    ax.scatter(wx, wy, c='black', marker='X', s=100, label='Waypoints', zorder=3)

    # 3. Setup Dynamic USV Tracks and Markers
    tracks = {}
    markers = {}
    colors = {1: 'red', 2: 'green', 3: 'blue', 4: 'cyan'}

    # Dynamic Labeling based on Scenario type
    labels = {1: 'Leader', 2: 'Follower', 3: 'Follower',
              4: 'AA USV' if is_shooting_scenario else 'Follower'}

    for usv_id in df['USV_ID'].unique():
        tracks[usv_id], = ax.plot([], [], color=colors.get(usv_id, 'gray'), linewidth=2, alpha=0.5)
        markers[usv_id] = ax.scatter([], [], color=colors.get(usv_id, 'gray'),
                                     label=labels.get(usv_id), s=120, edgecolors='black', zorder=4)

    # --- Setup USV Sensor/Weapon Radii ---
    # LOS and Activation belong to Leader (USV 1), WEZ belongs to AA (USV 4)
    usv_los_circle = plt.Circle((0, 0), usv_los, color='blue', alpha=0.2, fill=False, linestyle=':', linewidth=1.5,
                                label='USV LOS')
    usv_act_circle = plt.Circle((0, 0), activation_wez, color='orange', alpha=0.3, fill=False, linestyle='--',
                                linewidth=1.5, label='Activation Zone')
    usv_wez_circle = plt.Circle((0, 0), usv_wez, color='green', alpha=0.3, fill=False, linestyle='-', linewidth=2,
                                label='USV WEZ')

    if is_shooting_scenario:
        ax.add_patch(usv_los_circle)
        ax.add_patch(usv_act_circle)
        ax.add_patch(usv_wez_circle)

    # 4. Setup Hostiles, their Threat WEZ Cones, and Historical Tracks
    hostile_dots = []
    hostile_wedges = []
    hostile_tracks = []
    for _ in hostiles:
        h_track, = ax.plot([], [], color='red', linestyle='--', linewidth=2, alpha=0.5, zorder=2, label='Hostile Track')
        h_dot, = ax.plot([], [], 'rv', markersize=12, markeredgecolor='black', zorder=5, label='Hostile Threat')
        h_wedge = patches.Wedge(center=(0, 0), r=wez_radius, theta1=0, theta2=0,
                                color='red', alpha=0.15, zorder=1, label='Threat WEZ')
        ax.add_patch(h_wedge)
        hostile_tracks.append(h_track)
        hostile_dots.append(h_dot)
        hostile_wedges.append(h_wedge)

    # --- Setup Intercept, Shots, and Kill Markers ---
    # Add '_' prefix to label to dynamically hide from legend in non-shooting scenarios
    did_kill = t_kill != float('inf')

    int_label = 'Intercept Point' if is_shooting_scenario else '_Intercept'
    shot_label = 'Shot Fired' if is_shooting_scenario else '_Shot'
    kill_label = 'Hostile Destroyed' if (is_shooting_scenario and did_kill) else '_Kill'

    intercept_marker = ax.scatter([], [], color='red', marker='x', s=150, linewidths=2, label=int_label,
                                  zorder=6)
    shots_marker = ax.scatter([], [], color='orange', marker='o', s=80, edgecolors='black', label=shot_label,
                              zorder=5)
    kill_marker = ax.scatter([], [], color='magenta', marker='$K$', s=250, label=kill_label, zorder=7)

    # 5. Timer Display
    timer_text = ax.text(0.05, 0.95, '', transform=ax.transAxes, fontsize=14, fontweight='bold',
                         bbox=dict(facecolor='white', edgecolor='black', alpha=0.9))

    # Compile the Legend
    handles, legend_labels = ax.get_legend_handles_labels()
    by_label = dict(zip(legend_labels, handles))
    ax.legend(by_label.values(), by_label.keys(), loc='upper right', framealpha=0.9)

    # 6. Interactive Slider Setup
    ax_slider = plt.axes((0.15, 0.05, 0.7, 0.03), facecolor='lightgoldenrodyellow')
    time_slider = Slider(ax=ax_slider, label='Time (s)', valmin=0.0, valmax=max_time, valinit=max_time, valstep=0.1)

    # 7. Update Function
    def update(val):
        t = time_slider.val
        current_df = df[df['Time'] <= t]

        usv1_current_x, usv1_current_y = None, None
        usv4_current_x, usv4_current_y = None, None

        # --- Update USVs ---
        for usv_id in df['USV_ID'].unique():
            usv_data = current_df[current_df['USV_ID'] == usv_id]
            if not usv_data.empty:
                tracks[usv_id].set_data(usv_data['X'], usv_data['Y'])
                last_x, last_y = usv_data['X'].iloc[-1], usv_data['Y'].iloc[-1]
                markers[usv_id].set_offsets(np.column_stack([last_x, last_y]))

                if usv_id == 1:
                    usv1_current_x, usv1_current_y = last_x, last_y
                elif usv_id == 4:
                    usv4_current_x, usv4_current_y = last_x, last_y

            else:
                tracks[usv_id].set_data([], [])
                markers[usv_id].set_offsets(np.empty((0, 2)))

        # --- Update USV Sensors ---
        if is_shooting_scenario and usv1_current_x is not None and usv4_current_x is not None:
            # Anchor LOS and Activation to Leader (USV 1)
            usv_los_circle.center = (usv1_current_x, usv1_current_y)
            usv_act_circle.center = (usv1_current_x, usv1_current_y)
            # Anchor WEZ to AA Boat (USV 4)
            usv_wez_circle.center = (usv4_current_x, usv4_current_y)

            usv_los_circle.set_visible(True)
            usv_act_circle.set_visible(True)
            usv_wez_circle.set_visible(True)
        else:
            usv_los_circle.set_visible(True)
            usv_act_circle.set_visible(False)
            usv_wez_circle.set_visible(False)

        # --- Update Hostiles ---
        usv1_data = current_df[current_df['USV_ID'] == 1]
        idx = len(usv1_data) - 1 if not usv1_data.empty else 0

        hostile_is_dead = t >= t_kill

        for i, h in enumerate(hostiles):
            if hostile_is_dead:
                # Hostile is dead: hide active track dot and WEZ
                hostile_dots[i].set_visible(False)
                hostile_wedges[i].set_visible(False)

                # Get the location where the hostile died
                kill_idx = min(len(h.path_x) - 1, len(df[(df['Time'] <= t_kill) & (df['USV_ID'] == 1)]) - 1)
                if kill_idx >= 0:
                    hostile_tracks[i].set_data(h.path_x[:kill_idx + 1], h.path_y[:kill_idx + 1])
                    kill_marker.set_offsets(np.column_stack([h.path_x[kill_idx], h.path_y[kill_idx]]))
                    kill_marker.set_visible(True)
            else:
                # Hostile is alive: show dot, track, and WEZ, hide kill marker
                hostile_dots[i].set_visible(True)
                hostile_wedges[i].set_visible(True)
                kill_marker.set_visible(False)

                if hasattr(h, 'path_x') and len(h.path_x) > 0:
                    idx_safe = min(idx, len(h.path_x) - 1)
                    h_x, h_y = h.path_x[idx_safe], h.path_y[idx_safe]

                    # Update historical track up to the current safe index
                    hostile_tracks[i].set_data(h.path_x[:idx_safe + 1], h.path_y[:idx_safe + 1])

                    if idx_safe > 0:
                        dx = h_x - h.path_x[idx_safe - 1]
                        dy = h_y - h.path_y[idx_safe - 1]
                        h_psi = math.atan2(dy, dx)
                    else:
                        h_psi = getattr(h, 'psi', 0)
                else:
                    h_x, h_y, h_psi = h.x, h.y, getattr(h, 'psi', 0)
                    hostile_tracks[i].set_data([], [])

                h_deg = math.degrees(h_psi)
                hostile_dots[i].set_data([h_x], [h_y])
                hostile_wedges[i].set_center((h_x, h_y))
                hostile_wedges[i].set_theta1(h_deg - (wez_fov / 2))
                hostile_wedges[i].set_theta2(h_deg + (wez_fov / 2))

        # --- Update Combat Events (Shots & Intercept) ---
        aa_current_df = current_df[current_df['USV_ID'] == 4]
        shots_df = aa_current_df[aa_current_df['AA_Shot_Fired'] == 1]

        if not shots_df.empty:
            shots_marker.set_offsets(np.column_stack([shots_df['X'], shots_df['Y']]))
            shots_marker.set_visible(True)
        else:
            shots_marker.set_visible(False)

        # Intercept Point handling
        active_intercept = None
        if intercept_log and is_shooting_scenario and not hostile_is_dead:
            # Parse the dictionary: {'sim_time': [...], 'tcpa': [...], 'ix': [...], 'iy': [...]}
            times = intercept_log.get('sim_time', [])

            # Find all indices where the logged time is less than or equal to the slider time
            valid_indices = [idx for idx, time_val in enumerate(times) if time_val <= t]

            if valid_indices:
                latest_idx = valid_indices[-1]  # Get the most recent valid index
                # Construct an (x, y) tuple for the marker
                active_intercept = (intercept_log['ix'][latest_idx], intercept_log['iy'][latest_idx])

        if active_intercept:
            intercept_marker.set_offsets(np.column_stack([active_intercept[0], active_intercept[1]]))
            intercept_marker.set_visible(True)
        else:
            intercept_marker.set_visible(False)

        timer_text.set_text('Time: {:.1f} s'.format(t))
        ax.relim()
        ax.autoscale_view()
        fig.canvas.draw_idle()

    ax.set_xlim(-500, 4000)
    ax.set_ylim(-2000, 2000)
    time_slider.on_changed(update)
    update(max_time)

    print("\n[Interactive Viewer] Scrub the slider to find your exact frame. Close window to continue.")
    plt.show()