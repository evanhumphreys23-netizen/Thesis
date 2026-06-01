# movie.py
"""
Simulation Visualization and Animation
-----------------------------------------------------
This module handles the post-processing generation of dynamic visual outputs.
It reconstructs the simulation timeline from logged data and renders it into
a standalone HTML animation.

Key Features:
- Dynamic Artist Management: Efficiently updates matplotlib objects
  rather than redrawing the entire frame.
- HTML Rendering: Embed the animation into a portable web file.
- Synchronized Overlay: Overlays transient events (intercept points)
  using dynamic radar sweep periods.
- Direction Hostile WEZ Visualization

Context: Naval Postgraduate School - Thesis Research
"""

from __future__ import print_function, division
import matplotlib.pyplot as plt
import matplotlib.animation as animation
import matplotlib.patches as patches
import config
import math

plt.rcParams['animation.embed_limit'] = 70.0


def create_animation(logger_data, waypoints, hostiles, intercept_log, filename="simulation_movie.html"):
    """
    Orchestrates the creation and saving of the simulation animation.

    Args:
        logger_data (list): Raw CSV-style rows from the DataLogger.
        waypoints (list): Static route points.
        hostiles (list): Hostile objects (for path reconstruction).
        intercept_log (dict): Time-series of calculated intercepts.
        filename (str): Output filename (defaults to .html).
    """
    print("-" * 50)
    print("GENERATING MOVIE (HTML MODE)")
    print("-" * 50)

    # Ensure filename ends in .html
    if filename.endswith(".csv"):
        filename = filename.replace(".csv", ".html")
    elif not filename.endswith(".html"):
        filename += ".html"

    # 1. Data Parsing (Restructure flat log into per-ID dicts)
    fleet_history = {}

    # Indices: Time=0, ID=1, X=2, Y=3
    for row in logger_data:
        t, uid, x, y = row[0], row[1], row[2], row[3]

        if uid not in fleet_history:
            fleet_history[uid] = {'x': [], 'y': [], 'time': []}

        fleet_history[uid]['x'].append(x)
        fleet_history[uid]['y'].append(y)
        fleet_history[uid]['time'].append(t)

    # 2. Figure Setup
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.set_aspect('equal')
    ax.grid(True)
    ax.set_title("Simulation Playback")

    # Static Elements
    wx, wy = zip(*waypoints)
    ax.plot(wx, wy, 'k--*', label='Waypoints')

    # 3. Initialize Dynamic Artists (Fleet)
    colors = {1: 'r', 2: 'g', 3: 'b', 4: 'c'}
    fleet_dots = {}
    fleet_trails = {}

    for uid in fleet_history:
        dot, = ax.plot([], [], 'o', color=colors.get(uid, 'k'), zorder=5)
        fleet_dots[uid] = dot
        trail, = ax.plot([], [], '-', color=colors.get(uid, 'k'), alpha=0.5, linewidth=1)
        fleet_trails[uid] = trail

    # Initialize Dynamic Artists (Hostiles & WEZ Cones)
    hostile_dots = []
    hostile_trails = []
    hostile_wedges = []

    for _ in hostiles:
        h_dot, = ax.plot([], [], 'mv', zorder=5, label='Hostile')
        h_trail, = ax.plot([], [], 'm-.', alpha=0.5)

        # Initialize an empty wedge patch for the engagement window
        h_wedge = patches.Wedge(center=(0, 0), r=config.TARGET_WEZ, theta1=0, theta2=0,
                                color='red', alpha=0.15, zorder=1)
        ax.add_patch(h_wedge)

        hostile_dots.append(h_dot)
        hostile_trails.append(h_trail)
        hostile_wedges.append(h_wedge)

    # Accessories (Sensors/Geometry)
    los_circle = plt.Circle((0, 0), config.LOS_RANGE, color='g', fill=False, linestyle='--')
    ax.add_patch(los_circle)

    det_circle = plt.Circle((0, 0), config.INTERCEPT_ACTIVATION_DIST, color='gray', fill=False, linestyle=':',
                            alpha=0.3)
    ax.add_patch(det_circle)

    aa_circle = plt.Circle((-150, 0), config.AA_WEZ, color='cyan', fill=False, linestyle='--', alpha=0.4)
    ax.add_patch(aa_circle)

    intercept_marker, = ax.plot([], [], 'rx', markersize=12, markeredgewidth=3, visible=False)

    time_text = ax.text(0.02, 0.02, '', transform=ax.transAxes, fontsize=12,
                        bbox=dict(facecolor='white', alpha=0.7))

    # 4. Animation Frame Update Logic
    stride = 5  # Downsample factor to reduce file size
    if 1 not in fleet_history:
        print("Error: No data for Leader (ID 1). Cannot generate movie.")
        return

    total_frames = len(fleet_history[1]['time']) // stride
    print("Rendering {} frames... (This may take a minute)".format(total_frames))

    def update(frame_idx):
        """Callback to update plot artists for each animation frame."""
        real_idx = frame_idx * stride
        current_time = fleet_history[1]['time'][real_idx]

        # Update Fleet Positions
        leader_pos = (0, 0)
        aa_pos = (-150, 0)  # Default fallback just in case data is delayed

        # noinspection PyShadowingNames
        for uid, data in fleet_history.items():
            if real_idx < len(data['x']):
                cx = data['x'][real_idx]
                cy = data['y'][real_idx]
                fleet_dots[uid].set_data([cx], [cy])
                fleet_trails[uid].set_data(data['x'][:real_idx], data['y'][:real_idx])

                if uid == 1:
                    leader_pos = (cx, cy)
                elif uid == 4:
                    aa_pos = (cx, cy)

                # Update Hostile Positions & Directional WEZ
                for i, h in enumerate(hostiles):
                    if real_idx < len(h.path_x):
                        # --- HOSTILE IS ALIVE ---
                        hx = h.path_x[real_idx]
                        hy = h.path_y[real_idx]

                        # Reset to standard threat visuals (required for animation looping)
                        hostile_dots[i].set_data([hx], [hy])
                        hostile_dots[i].set_marker('v')
                        hostile_dots[i].set_color('m')
                        hostile_dots[i].set_markersize(8)

                        hostile_trails[i].set_data(h.path_x[:real_idx], h.path_y[:real_idx])
                        hostile_trails[i].set_color('m')

                        # DYNAMIC HEADING CALCULATION
                        if real_idx > 0:
                            prev_hx = h.path_x[real_idx - 1]
                            prev_hy = h.path_y[real_idx - 1]
                            h_psi = math.atan2(hy - prev_hy, hx - prev_hx)
                        elif len(h.path_x) > 1:
                            # Fallback for the very first frame
                            next_hx = h.path_x[real_idx + 1]
                            next_hy = h.path_y[real_idx + 1]
                            h_psi = math.atan2(next_hy - hy, next_hx - hx)
                        else:
                            h_psi = 0.0

                        # Calculate the Wedge bounds
                        heading_deg = math.degrees(h_psi)
                        theta1 = heading_deg - config.WEZ_FOV_DEG
                        theta2 = heading_deg + config.WEZ_FOV_DEG

                        # Update the Matplotlib Wedge Object
                        hostile_wedges[i].set_center((hx, hy))
                        hostile_wedges[i].set_theta1(theta1)
                        hostile_wedges[i].set_theta2(theta2)
                        hostile_wedges[i].set_alpha(0.15)  # Turn cone ON

                    else:
                        # --- HOSTILE IS DESTROYED ---
                        if len(h.path_x) > 0:
                            last_hx = h.path_x[-1]
                            last_hy = h.path_y[-1]

                            # 1. Trigger Explosion Marker
                            hostile_dots[i].set_data([last_hx], [last_hy])
                            hostile_dots[i].set_marker('*')
                            hostile_dots[i].set_color('darkorange')
                            hostile_dots[i].set_markersize(18)

                            # 2. Fade the dead track to gray
                            hostile_trails[i].set_data(h.path_x, h.path_y)
                            hostile_trails[i].set_color('gray')

                            # 3. Turn the WEZ cone OFF
                            hostile_wedges[i].set_alpha(0.0)

        # Update Sensor Rings (Attached to Leader)
        los_circle.center = leader_pos
        det_circle.center = leader_pos
        aa_circle.center = aa_pos

        # Update Intercept Point (Synchronization)
        active_int = False
        if len(intercept_log['sim_time']) > 0:
            for k in range(len(intercept_log['sim_time']) - 1, -1, -1):
                log_t = intercept_log['sim_time'][k]

                # Epsilon added to absorb floating point rounding errors
                if abs(log_t - current_time) <= (config.SENSOR_SWEEP_PERIOD + 1e-4):
                    ix = intercept_log['ix'][k]
                    iy = intercept_log['iy'][k]
                    intercept_marker.set_data([ix], [iy])
                    active_int = True
                    break
                if log_t < current_time - 2.0:
                    break

        intercept_marker.set_visible(active_int)
        time_text.set_text("Time: {:.1f}s".format(current_time))

        return list(fleet_dots.values()) + list(fleet_trails.values()) + \
            hostile_dots + hostile_trails + hostile_wedges + [los_circle, det_circle, aa_circle,
                                                              intercept_marker, time_text]

    # 5. Rendering & Saving via HTML Writer
    ani = animation.FuncAnimation(fig, update, frames=total_frames, interval=50, blit=False)

    try:
        html_content = ani.to_jshtml()
        with open(filename, "w") as f:
            f.write(html_content)
        print("Movie saved successfully to: {}".format(filename))
    except Exception as e:
        print("Error saving HTML animation: {}".format(e))
