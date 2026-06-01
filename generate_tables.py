import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# ==========================================
# GLOBAL FONT OVERRIDE FOR THESIS READABILITY
# ==========================================
plt.rcParams.update({
    'font.size': 14,  # General font size
    'axes.titlesize': 16,  # Subplot titles
    'axes.labelsize': 14,  # X/Y axis labels
    'xtick.labelsize': 14,  # X axis tick numbers (Standard Cartesian)
    'ytick.labelsize': 14,  # Y axis tick numbers (Standard Cartesian)
    'legend.fontsize': 14,  # Legend text
    'figure.titlesize': 18  # Main figure title
})


# ==========================================


def preprocess_master_df(df):
    """Reconstructs tactical constraints from the raw wide-format USV data."""
    # 1. Leader Transit Time
    df['Transit_Time_sec'] = df['USV1_Transit_Time_sec']

    # 2. Core Fleet Metrics (Max of USV 1, 2, and 3)
    df['Flotilla_Fuel_kg'] = df[['USV1_Fuel_Burned_kg', 'USV2_Fuel_Burned_kg', 'USV3_Fuel_Burned_kg']].max(axis=1)
    df['Flotilla_Exposure_sec'] = df[['USV1_WEZ_Exposure_sec', 'USV2_WEZ_Exposure_sec', 'USV3_WEZ_Exposure_sec']].max(
        axis=1)

    # 3. Isolated AA Metrics for the Appendix Tables
    df['AA_Fuel_kg'] = df['USV4_Fuel_Burned_kg']
    df['AA_Exposure_sec'] = df['USV4_WEZ_Exposure_sec']

    #4. Percentage of Transit time exposed
    df['Flotilla_Exposure_Percentage'] = (df['Flotilla_Exposure_sec'] / df['Transit_Time_sec']) * 100
    return df


def generate_scenario_summary_stats(df):
    """Calculates and prints summary statistics to the console for manual LaTeX entry."""
    metrics = {
        'Transit_Time_sec': 'Transit Time (s)',
        'Flotilla_Fuel_kg': 'Flotilla Fuel Burned (kg)',
        'Flotilla_Exposure_sec': 'Flotilla WEZ Exposure (s)',
        'AA_Fuel_kg': 'AA Fuel Burned (kg)',
        'AA_Exposure_sec': 'AA WEZ Exposure (s)',
        'Flotilla_Exposure_Percentage': 'Flotilla Exposure Percentage (%)'
    }

    # Extended table width to 75 to account for the wider metric column
    print("\n" + "=" * 75)
    print("RAW STATISTICAL DATA FOR TABLES")
    print("=" * 75 + "\n")

    for scenario in sorted(df['Scenario'].unique()):
        scenario_df = df[df['Scenario'] == scenario]

        print("-" * 75)
        print("SCENARIO {}".format(scenario))
        print("-" * 75)

        # Print a clean header for the console
        print("{:<35} | {:<8} | {:<8} | {:<8} | {:<8}".format("Metric", "Mean", "StdDev", "Min", "Max"))
        print("-" * 75)

        for col, display_name in metrics.items():
            if col in scenario_df.columns:
                mean_val = scenario_df[col].mean()
                std_val = scenario_df[col].std()
                min_val = scenario_df[col].min()
                max_val = scenario_df[col].max()

                # FIX: Changed {:<25} to {:<35} to match the header and fit the 32-character string
                print("{:<35} | {:<8.2f} | {:<8.2f} | {:<8.2f} | {:<8.2f}".format(
                    display_name,
                    mean_val if pd.notna(mean_val) else 0.0,
                    std_val if pd.notna(std_val) else 0.0,
                    min_val if pd.notna(min_val) else 0.0,
                    max_val if pd.notna(max_val) else 0.0
                ))
        print("\n")
def generate_polar_plots(df, out_dir="figs"):
    """
    Generates a 2x3 grid of polar (compass) plots showing Mean Fleet Exposure
    as a function of the hostile approach angle.
    """
    print("Generating Polar Plots...")
    os.makedirs(out_dir, exist_ok=True)

    fig, axes = plt.subplots(3, 2, subplot_kw={'projection': 'polar'}, figsize=(10, 15))
    axes = axes.flatten()

    angles_deg = sorted(df['Approach_Angle'].unique())
    angles_rad = np.deg2rad(angles_deg)
    angles_rad = np.append(angles_rad, angles_rad[0])

    global_max_exp = df['Flotilla_Exposure_sec'].max()

    for i, scenario in enumerate(sorted(df['Scenario'].unique())):
        ax = axes[i]
        scenario_df = df[df['Scenario'] == scenario]

        mean_exp = scenario_df.groupby('Approach_Angle')['Flotilla_Exposure_sec'].mean().reindex(angles_deg).values
        mean_exp = np.nan_to_num(mean_exp)
        mean_exp = np.append(mean_exp, mean_exp[0])

        ax.plot(angles_rad, mean_exp, color='red', linewidth=2, linestyle='solid')
        ax.fill(angles_rad, mean_exp, color='red', alpha=0.3)

        # Formatting
        ax.set_title('Scenario {}'.format(scenario), fontweight='bold', va='bottom', pad=20)
        ax.set_theta_zero_location('E')
        ax.set_theta_direction(1)

        # ==========================================
        # RADIAL TICK DECLUTTERING
        # ==========================================
        # 1. Shift the radial text to 22.5 degrees so it floats between the outer approach angle text
        ax.set_rlabel_position(22.5)

        # 2. Force the concentric circles to only draw every 40 seconds (0, 40, 80, 120, etc.)
        # np.arange steps from 0 to slightly above your max, in increments of 40
        max_tick_limit = int(global_max_exp) + 40
        ax.set_yticks(np.arange(0, max_tick_limit, 40))
        # ==========================================

        # FORCE POLAR TICK SIZES
        ax.tick_params(axis='x', labelsize=14, pad=10)  # Outer degree angles
        ax.tick_params(axis='y', labelsize=12)  # Inner concentric circles

        ax.set_ylim(0, global_max_exp + 2)

    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, 'Polar_Exposure_Grid.png'), dpi=300)
    plt.close()
    print("Polar plots saved.")


def generate_pareto_plots(df, out_dir="figs"):
    """
    Generates the Pareto frontier scatter plot (Fuel vs Exposure).
    """
    print("Generating Pareto Frontier Scatter Plot...")
    os.makedirs(out_dir, exist_ok=True)
    sns.set_theme(style="whitegrid", rc={"axes.labelsize": 16, "xtick.labelsize": 14, "ytick.labelsize": 14})

    stats = df.groupby('Scenario').agg({
        'Flotilla_Exposure_sec': ['mean', 'std'],
        'Flotilla_Fuel_kg': ['mean', 'std']
    })

    scenarios = stats.index.values
    exp_mean = stats['Flotilla_Exposure_sec']['mean'].values
    exp_std = stats['Flotilla_Exposure_sec']['std'].values
    fuel_mean = stats['Flotilla_Fuel_kg']['mean'].values
    fuel_std = stats['Flotilla_Fuel_kg']['std'].values

    plt.figure(figsize=(10, 6))

    plt.errorbar(exp_mean, fuel_mean, xerr=exp_std, yerr=fuel_std, fmt='o',
                 color='black', ecolor='gray', capsize=5, markersize=8)

    for i, txt in enumerate(scenarios):
        # Slightly increased text size for the scenario labels on the plot
        plt.annotate("S{}".format(txt), (exp_mean[i], fuel_mean[i]),
                     textcoords="offset points", xytext=(10, 12), ha='center', fontweight='bold', fontsize=14)

    plt.xlabel('Mean Flotilla WEZ Exposure (Seconds)', fontweight='bold')
    plt.ylabel('Mean Flotilla Fuel Burn (kg)', fontweight='bold')

    plt.savefig(os.path.join(out_dir, 'Pareto_Fuel_vs_Exposure.png'), dpi=300)
    plt.close()

    print("Pareto plot saved.\n")


def generate_mes_radar_plots(mes_path, out_dir="figs"):
    """
    Generates a single 2x2 grid of Radar (Spider) Charts.
    """
    print("Generating 2x2 MES Radar Grid...")
    os.makedirs(out_dir, exist_ok=True)
    df = pd.read_csv(mes_path)

    profiles = [
        'Profile A (Force Protection)',
        'Profile B (Offense)',
        'Profile C (Logistics)',
        'Profile D (Neutral)'
    ]

    axes_labels = ['Survivability', 'Potency', 'Time Efficiency', 'Fuel Efficiency']
    angles = np.linspace(0, 2 * np.pi, len(axes_labels), endpoint=False).tolist()
    angles += angles[:1]

    b1_row = df[df['Scenario'] == 1].iloc[0]
    b1_vals = [b1_row['Norm_Exposure'], b1_row['Norm_Potency'], b1_row['Norm_Time'], b1_row['Norm_Fuel']]
    b1_vals += b1_vals[:1]

    fig, axes = plt.subplots(2, 2, figsize=(16, 16), subplot_kw=dict(polar=True))
    axes = axes.flatten()

    for i, profile in enumerate(profiles):
        ax = axes[i]

        winner_idx = df[profile].idxmax()
        winner_row = df.loc[winner_idx]
        winner_scenario = int(winner_row['Scenario'])

        winner_vals = [winner_row['Norm_Exposure'], winner_row['Norm_Potency'], winner_row['Norm_Time'],
                       winner_row['Norm_Fuel']]
        winner_vals += winner_vals[:1]

        # Formatting the axes with forced larger text and padding
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(axes_labels, color='black', size=16, fontweight='bold')
        ax.tick_params(axis='x', pad=25)  # Pushes the large text away from the polygon

        ax.set_rlabel_position(45)

        ax.set_yticks([0.25, 0.5, 0.75, 1.0])
        ax.set_yticklabels(["0.25", "0.50", "0.75", "1.00"], color="black", size=14, fontweight='bold')
        ax.set_ylim(0, 1.05)

        # Plot Baseline
        ax.plot(angles, b1_vals, linewidth=2, linestyle='dashed', color='blue', label='Baseline (Scenario 1)')
        ax.fill(angles, b1_vals, 'blue', alpha=0.1)

        # Plot the Winner
        if winner_scenario != 1:
            ax.plot(angles, winner_vals, linewidth=3, linestyle='solid', color='red',
                    label='Winner (Scenario {})'.format(winner_scenario))
            ax.fill(angles, winner_vals, 'red', alpha=0.25)

        ax.set_title(profile, size=18, fontweight='bold', pad=30)

        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=16)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(out_dir, 'MES_Radar_Grid.png'), dpi=300)
    plt.close()
    print("Radar grid saved.")


def generate_mes_stacked_bars(mes_path, out_dir="figs"):
    """
    Generates a single 2x2 grid of Stacked Bar Charts.
    """
    print("Generating 2x2 MES Stacked Bar Grid...")
    os.makedirs(out_dir, exist_ok=True)
    df = pd.read_csv(mes_path)

    profiles = {
        'Profile A (Force Protection)': {'W_E': 0.45, 'W_P': 0.15, 'W_T': 0.20, 'W_F': 0.20},
        'Profile B (Offense)': {'W_E': 0.15, 'W_P': 0.45, 'W_T': 0.25, 'W_F': 0.15},
        'Profile C (Logistics)': {'W_E': 0.15, 'W_P': 0.15, 'W_T': 0.25, 'W_F': 0.45},
        'Profile D (Neutral)': {'W_E': 0.25, 'W_P': 0.25, 'W_T': 0.25, 'W_F': 0.25}
    }

    scenarios = ['Scenario {}'.format(int(s)) for s in df['Scenario']]

    fig, axes = plt.subplots(2, 2, figsize=(18, 14))
    axes = axes.flatten()

    for i, (profile, w) in enumerate(profiles.items()):
        ax = axes[i]

        w_exp = df['Norm_Exposure'] * w['W_E']
        w_pot = df['Norm_Potency'] * w['W_P']
        w_time = df['Norm_Time'] * w['W_T']
        w_fuel = df['Norm_Fuel'] * w['W_F']

        ax.bar(scenarios, w_exp, label='Survivability Weight (W: {})'.format(w['W_E']), color='firebrick')
        ax.bar(scenarios, w_pot, bottom=w_exp, label='Potency Weight (W: {})'.format(w['W_P']), color='indigo')
        ax.bar(scenarios, w_time, bottom=w_exp + w_pot, label='Time Weight (W: {})'.format(w['W_T']), color='steelblue')
        ax.bar(scenarios, w_fuel, bottom=w_exp + w_pot + w_time, label='Fuel Weight (W: {})'.format(w['W_F']),
               color='forestgreen')

        ax.set_ylabel('Total Utility Score', fontweight='bold', fontsize=16)
        ax.set_title(profile, fontsize=18, fontweight='bold', pad=15)

        # Ensure tick labels on the stacked bars inherit the larger sizes
        ax.tick_params(axis='x', labelsize=14)
        ax.tick_params(axis='y', labelsize=14)

        ax.set_ylim(0, 1.1)

        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=16)

    plt.tight_layout(rect=(0, 0.05, 1, 0.95))
    plt.savefig(os.path.join(out_dir, 'MES_StackedBar_Grid.png'), dpi=300)
    plt.close()
    print("Stacked bar grid saved.\n")


if __name__ == "__main__":
    csv_path = "Processed_Data/Master_Summary_Matrix.csv"
    mes_path = "Processed_Data/MES_Results.csv"
    try:
        raw_df = pd.read_csv(csv_path)

        # Apply the tactical constraints before generating outputs
        master_df = preprocess_master_df(raw_df)

        # --- Section 4.1 ---
        generate_scenario_summary_stats(master_df)

        # --- Section 4.2 ---
        generate_polar_plots(master_df)
        generate_pareto_plots(master_df)

        # --- Section 4.3 ---
        generate_mes_radar_plots(mes_path)
        generate_mes_stacked_bars(mes_path)

    except FileNotFoundError:
        print(f"Error: Could not find {csv_path}. Run DataPipeline first.")