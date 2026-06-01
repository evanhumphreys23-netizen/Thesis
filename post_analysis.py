# post_analysis.py
"""
Post-Simulation Data Visualization
-----------------------------------------------------
Ingests in-memory logger data to generate immediate tactical plots
for single-run tuning, bypassing the need for secondary I/O scripts.
"""

import pandas as pd
import matplotlib
matplotlib.use('TkAgg')
import config
import matplotlib.pyplot as plt

Y_MAX_SPEED = 20.0
Y_MAX_PH = 1.05
Y_MAX_RANGE = 3000.0
Y_MAX_FORCE = 220.0
Y_MAX_FUEL = 1.5
Y_MAX_EXPOSE = 150


def generate_plots(logger_data, logger_header):
    """
    Generates three specialized tuning plots from the active simulation memory.
    """
    # Convert raw memory list into a Pandas DataFrame instantly
    df = pd.DataFrame(logger_data, columns=logger_header)

    if df.empty:
        print("Error: No data to plot.")
        return

    plt.rcParams.update({
        'font.size': 14,  # General font size
        'axes.titlesize': 16,  # Subplot titles
        'axes.labelsize': 14,  # X/Y axis labels
        'xtick.labelsize': 12,  # X axis tick numbers
        'ytick.labelsize': 12,  # Y axis tick numbers
        'legend.fontsize': 12,  # Legend text
        'figure.titlesize': 18,  # Main figure title
        'lines.linewidth': 2  # Default line width
    })

    # ---------------------------------------------------------
    # PLOT 1: AA USV Combat Telemetry (Speed, Ph, Range)
    # ---------------------------------------------------------
    aa_df = df[df['USV_ID'] == 4].copy()
    if not aa_df.empty:
        # 3-pane vertically stacked plot sharing the X (Time) axis
        fig1, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
        #fig1.suptitle('AA USV (ID: 4) Combat Telemetry', fontsize=14, fontweight='bold')

        # Pane A: Speed
        ax1.plot(aa_df['Time'], aa_df['Speed'], color='blue', linewidth=2)
        ax1.set_ylabel('Speed (m/s)', fontweight='bold')
        ax1.grid(True, linestyle='--', alpha=0.7)
        ax1.set_ylim(0, Y_MAX_SPEED)

        # Pane B: Probability of Hit (Ph)
        import config
        ax2.plot(aa_df['Time'], aa_df['AA_Ph'], color='green', linewidth=2, label='P_h Surface')

        # 1. Add the Minimum Shoot Threshold Line
        ax2.axhline(y=config.AA_SHOOT_THRESH, color='purple', linestyle=':', linewidth=2, label='Shoot Threshold')

        # 2. Add Tactical Symbology for Weapon Release
        # Filter the dataframe to only the exact time-steps where a shot was fired
        aa_df['Prev_Ph'] = aa_df['AA_Ph'].shift(1)

        shots_df = aa_df[aa_df['AA_Shot_Fired'] == 1]

        if not shots_df.empty:
            hits = shots_df[shots_df['AA_Target_Hit'] == 1]
            misses = shots_df[shots_df['AA_Target_Hit'] == 0]

            # Plot Green Stars for Hits (using Time and Prev_Ph)
            if not hits.empty:
                ax2.scatter(hits['Time'], hits['Prev_Ph'], color='lime', marker='*', s=200, edgecolor='black',
                            label='Hit', zorder=5)
            # Plot Red 'X's for Misses (using Time and Prev_Ph)
            if not misses.empty:
                ax2.scatter(misses['Time'], misses['Prev_Ph'], color='red', marker='X', s=150, edgecolor='black',
                            label='Miss', zorder=5)

        ax2.set_ylabel('Hit Probability (P_h)', fontweight='bold')
        ax2.legend(loc='upper left')
        ax2.grid(True, linestyle='--', alpha=0.7)
        ax2.set_ylim(-0.10, 1.05)  # Ph is always 0 to 1

        # Pane C: Range to Threat
        ax3.plot(aa_df['Time'], aa_df['AA_Dist'], color='green', linewidth=2)
        ax3.set_ylabel('Range to Hostile (m)', fontweight='bold')
        ax3.set_xlabel('Simulation Time (s)', fontweight='bold')
        ax3.grid(True, linestyle='--', alpha=0.7)
        ax3.set_ylim(-10, Y_MAX_RANGE+500)

        plt.tight_layout()

        # ---------------------------------------------------------
        # PLOT 2: APF Force Components per Platform
        # ---------------------------------------------------------
        fig2, (ax_net, ax_components) = plt.subplots(2, 1, figsize=(10, 8), sharex=True)
        #fig2.suptitle('APF Vector Components and Net Magnitude per Platform', fontsize=14, fontweight='bold')

        colors = {1: 'red', 2: 'green', 3: 'blue', 4: 'cyan'}
        labels = {1: 'Leader (ID:1)', 2: 'Follower (ID:2)', 3: 'Follower (ID:3)', 4: 'Follower (ID:4)'}

        for usv_id in df['USV_ID'].unique():
            usv_df = df[df['USV_ID'] == usv_id]

            # Top Pane: Net Force Magnitude (All USVs)
            ax_net.plot(usv_df['Time'], usv_df['Force_Mag'],
                        color=colors.get(usv_id, 'black'), label=labels.get(usv_id, f"USV {usv_id}"))

            # Bottom Pane: X and Y components (Focused purely on the AA USV for tuning)
            if usv_id == 4:
                ax_components.plot(usv_df['Time'], usv_df['X_FORCE_MAG'],
                                   color='cyan', linestyle='--', label="USV (ID:4) X-Force")
                ax_components.plot(usv_df['Time'], usv_df['Y_FORCE_MAG'],
                                   color='darkblue', linestyle=':', label="USV (ID:4) Y-Force")

        ax_net.set_ylabel('Net Magnitude', fontweight='bold')
        ax_net.legend(loc='upper right')
        ax_net.grid(True, linestyle='--', alpha=0.7)
        ax_net.set_ylim(-10, Y_MAX_FORCE)

        ax_components.set_xlabel('Simulation Time (s)', fontweight='bold')
        ax_components.set_ylabel('Directional Force', fontweight='bold')
        ax_components.legend(loc='upper right')
        ax_components.grid(True, linestyle='--', alpha=0.7)
        ax_components.set_ylim(-1*Y_MAX_FORCE, Y_MAX_FORCE)

        plt.tight_layout()

    # ---------------------------------------------------------
    # PLOT 3: Cumulative Threat Exposure Time
    # ---------------------------------------------------------
    fig3, ax_exp = plt.subplots(figsize=(10, 5))
    #fig3.suptitle('Cumulative USV Exposure Time', fontsize=14, fontweight='bold')

    for usv_id in df['USV_ID'].unique():
        usv_df = df[df['USV_ID'] == usv_id]
        ax_exp.plot(usv_df['Time'], usv_df['Exposure_Time'],
                    color=colors.get(usv_id, 'black'), label=labels.get(usv_id, "USV {}".format(usv_id)))

    ax_exp.set_xlabel('Simulation Time (s)', fontweight='bold')
    ax_exp.set_ylabel('Exposure Time (s)', fontweight='bold')
    ax_exp.legend()
    ax_exp.grid(True, linestyle='--', alpha=0.7)
    ax_exp.set_ylim(-10, Y_MAX_EXPOSE)

    # ---------------------------------------------------------
    # PLOT 4: APF Tug-of-War (Attraction vs Repulsion)
    # ---------------------------------------------------------
    if 'F_Attract' in df.columns:
        fig4, (ax_leader, ax_aa) = plt.subplots(2, 1, figsize=(10, 10), sharex=True)
        #fig4.suptitle('APF Tug-of-War: Motivation vs. Survival', fontsize=16, fontweight='bold')

        def plot_tug_of_war(ax, platform_df, title, ymin, ymax):
            """Helper function to format the 1D Force Projection"""
            # 1. Mirror the repulsion forces across the X-axis
            rep_hostile_neg = platform_df['F_Repulse_Hostile'] * -1.0
            rep_fleet_neg = platform_df['F_Repulse_Fleet'] * -1.0

            # 2. Calculate the 1D Scalar Net (Who is winning?)
            scalar_net = platform_df['F_Attract'] + rep_hostile_neg + rep_fleet_neg

            # 3. Plot the individual components
            ax.plot(platform_df['Time'], platform_df['F_Attract'], label='+ Attraction', color='blue', linewidth=2)
            ax.plot(platform_df['Time'], rep_hostile_neg, label='- Repulsion (Threat)', color='red', linestyle='--')
            ax.plot(platform_df['Time'], rep_fleet_neg, label='- Repulsion (Fleet)', color='green', linestyle=':')

            # 4. Plot the Net Scalar Force
            ax.plot(platform_df['Time'], scalar_net, label='Net Scalar Force', color='magenta', linewidth=5,
                    alpha=0.5, linestyle='-.')

            # 5. Add the Equilibrium Baseline
            ax.axhline(0, color='gray', linewidth=2, linestyle='-', zorder=1)

            # Formatting
            ax.set_title(title, fontweight='bold')
            ax.set_ylabel('Force Projection', fontweight='bold')
            ax.legend(loc='upper right')
            ax.grid(True, alpha=0.5)
            ax.set_ylim(ymin, ymax)

        # TOP PANE: Leader (ID 1)
        leader_df = df[df['USV_ID'] == 1]
        if not leader_df.empty:
            #plot_tug_of_war(ax_leader, leader_df, 'Leader (USV 1): Route Execution vs. Evasion')
            plot_tug_of_war(ax_leader, leader_df, '', -1*Y_MAX_FORCE, 50)

        # BOTTOM PANE: AA USV (ID 4)
        aa_df = df[df['USV_ID'] == 4]
        if not aa_df.empty:
            #plot_tug_of_war(ax_aa, aa_df, 'AA USV (USV 4): Intercept Geometry vs. Collision Avoidance')
            plot_tug_of_war(ax_aa, aa_df, '', -10, Y_MAX_FORCE)
            ax_aa.set_xlabel('Simulation Time (s)', fontweight='bold')

        plt.tight_layout()

        # ---------------------------------------------------------
        # PLOT 5: Fuel Burn
        # ---------------------------------------------------------
        fig5, ax_exp = plt.subplots(figsize=(10, 5))
        #fig5.suptitle('Fuel Burn', fontsize=14, fontweight='bold')

        for usv_id in df['USV_ID'].unique():
            usv_df = df[df['USV_ID'] == usv_id]
            ax_exp.plot(usv_df['Time'], usv_df['Fuel_Burn'],
                        color=colors.get(usv_id, 'black'), label=labels.get(usv_id, "USV {}".format(usv_id)))

        ax_exp.set_xlabel('Simulation Time (s)', fontweight='bold')
        ax_exp.set_ylabel('Fuel Burn (kg)', fontweight='bold')
        ax_exp.legend()
        ax_exp.grid(True, linestyle='--', alpha=0.7)
        ax_exp.set_ylim(-.10, Y_MAX_FUEL)
    # Render all plots simultaneously
    plt.show()
