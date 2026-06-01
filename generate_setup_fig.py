import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import math


def generate_setup_figure():
    fig, ax = plt.subplots(figsize=(8, 8))

    # 1. Setup the Grid and Limits
    ax.set_xlim(-500, 3000)
    ax.set_ylim(-500, 2000)
    ax.set_xlabel("X Position (meters)", fontsize=12, fontweight='bold')
    ax.set_ylabel("Y Position (meters)", fontsize=12, fontweight='bold')
    ax.grid(True, linestyle='--', alpha=0.6)
    ax.set_aspect('equal')

    # 2. Draw the Plotted Track (Waypoints)
    waypoints = [(0, 0), (2000, 0), (2500, 500)]
    wx, wy = zip(*waypoints)
    ax.plot(wx, wy, 'k--', linewidth=2, label="Intended Navigational Route")
    ax.scatter(wx, wy, c='black', marker='X', s=100, zorder=5)

    for i, (x, y) in enumerate(waypoints):
        ax.annotate(f"WP {i+1}", (x, y), textcoords="offset points", xytext=(-15, 15), fontsize=10)

    # 3. Draw the USV Formation (Diamond Pattern at Origin)
    usvs = [
        (-100, 0, 'red', 'Leader'),
        (-200, 100, 'green', 'Follower (Port)'),
        (-200, -100, 'blue', 'Follower (Stbd)'),
        (-300, 0, 'cyan', 'AA Escort / Follower')
    ]

    for x, y, color, label in usvs:
        # Added label=label here
        ax.plot(x, y, marker='^', color=color, markersize=12, linestyle='None', label=label)
        # ax.annotate(label, (x, y), textcoords="offset points", xytext=(10, -10), fontsize=9) # Uncomment to keep text on the grid

    # 4. Draw the Hostile Spawn Area
    hostile_x, hostile_y = 2000, 500
    ax.plot(hostile_x, hostile_y, marker='v', color='red', markersize=14, label="Hostile Spawn Point")

    # Draw Threat Vector
    ax.annotate("", xy=(1000, 250), xytext=(hostile_x, hostile_y),
                arrowprops=dict(arrowstyle="->", color="red", lw=2, ls='--'))
    ax.text(1100, 375, "Threat Intercept Vector", color='red', rotation=15, fontsize=10)

    # 5. Draw the Compass Rose (Top Left)
    compass_x, compass_y = 0, 1500
    ax.plot(compass_x, compass_y, marker='+', color='black', markersize=30)
    ax.text(compass_x, compass_y + 150, "N (090°)", ha='center', fontweight='bold')
    ax.text(compass_x + 150, compass_y, "E (000°)", va='center', fontweight='bold')

    # 6. Formatting and Legend
    # loc='best' will let matplotlib automatically find the empty space
    ax.legend(loc='best', framealpha=1.0)
    #plt.title("TRADES Initialization Geometry & Experimental Setup", fontsize=14, fontweight='bold')

    # Save as high-quality vector PDF for LaTeX
    plt.tight_layout()
    plt.savefig("Experimental_Setup.png", format='png', dpi=300)
    print("Saved 'Experimental_Setup.pdf' successfully.")


if __name__ == "__main__":
    generate_setup_figure()