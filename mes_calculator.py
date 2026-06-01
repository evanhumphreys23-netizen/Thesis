import os
import pandas as pd
import numpy as np
import config  # Required to access max_sim_time, max_burn_rate, etc.
from logistics import calculate_burn_rate


def calculate_mes(csv_path="Processed_Data/Master_Summary_Matrix.csv", out_dir="Processed_Data"):
    print("Calculating Mission Effectiveness Scores (MES) using Absolute Doctrinal Bounds...")
    os.makedirs(out_dir, exist_ok=True)

    # 1. Load Data and Reconstruct Tactical Constraints
    df = pd.read_csv(csv_path)

    # Mathematically fuse the raw columns into our doctrinal constraints
    df['Flotilla_Exposure_sec'] = df[['USV1_WEZ_Exposure_sec', 'USV2_WEZ_Exposure_sec', 'USV3_WEZ_Exposure_sec']].max(
        axis=1)
    df['Flotilla_Fuel_kg'] = df[['USV1_Fuel_Burned_kg', 'USV2_Fuel_Burned_kg', 'USV3_Fuel_Burned_kg']].max(axis=1)
    df['Transit_Time_sec'] = df['USV1_Transit_Time_sec']

    # --- 2. EXTRACT B1 BASELINE VALUES ---
    b1_df = df[df['Scenario'] == 1]
    if b1_df.empty:
        print("CRITICAL ERROR: Scenario 1 (B1) data missing. Cannot establish baseline bounds.")
        return

    b1_mean_transit = b1_df['Transit_Time_sec'].mean()
    b1_max_exposure = b1_df['Flotilla_Exposure_sec'].max()

    # Get Scenario Means for the actual scoring
    means_df = df.groupby('Scenario').agg({
        'Flotilla_Exposure_sec': 'mean',
        'Flotilla_Fuel_kg': 'mean',
        'Transit_Time_sec': 'mean'
    }).reset_index()

    # Add Potency (Scenario 1 & 6 = 4, others = 3)
    means_df['Potency'] = means_df['Scenario'].apply(lambda x: 4 if x in [1, 6] else 3)

    # --- 3. DEFINE ABSOLUTE DOCTRINAL BOUNDS ---
    # Calculate the fixed spatial distance of the route
    track_distance = b1_mean_transit * config.BASE_SPEED
    absolute_min_time = track_distance / config.SPRINT_SPEED

    # Convert Raw Exposure to Exposure Percentage
    means_df['Exposure_Pct'] = means_df['Flotilla_Exposure_sec'] / means_df['Transit_Time_sec']

    # Calculate Hydrodynamic Fuel Bounds based on kg/m efficiency
    # Max Fuel = Driving the whole track at the worst efficiency (Hump Speed / Base Speed)
    max_fuel_burn = (calculate_burn_rate(config.BASE_SPEED) * config.SIM_DURATION)

    # Min Fuel = Driving the whole track at the best efficiency (Planing Sprint)
    min_fuel_burn = 0

    bounds = {
        'E_pct_min': 0.0,  # 0% of transit spent exposed
        'E_pct_max': 1.0,  # 100% of transit spent exposed

        'F_min': min_fuel_burn, # Smallest amount of fuel burned
        'F_max': max_fuel_burn, # Maximum amount of fuel burned

        'T_trans_min': absolute_min_time,
        'T_trans_max': config.SIM_DURATION,

        'P_min': 0.0,
        'P_max': 4.0
    }

    # --- 4. APPLY BOUNDED MIN-MAX NORMALIZATION ---
    # Exposure is now normalized based on Percentage!
    means_df['Norm_Exposure'] = ((bounds['E_pct_max'] - means_df['Exposure_Pct']) / max(1e-6, (
            bounds['E_pct_max'] - bounds['E_pct_min']))).clip(0, 1)

    means_df['Norm_Fuel'] = ((bounds['F_max'] - means_df['Flotilla_Fuel_kg']) / max(1e-6, (
            bounds['F_max'] - bounds['F_min']))).clip(0, 1)

    means_df['Norm_Time'] = ((bounds['T_trans_max'] - means_df['Transit_Time_sec']) / max(1e-6, (
            bounds['T_trans_max'] - bounds['T_trans_min']))).clip(0, 1)

    means_df['Norm_Potency'] = ((means_df['Potency'] - bounds['P_min']) / max(1e-6, (
            bounds['P_max'] - bounds['P_min']))).clip(0, 1)
    # 5. Define Commander's Intent Weighting Profiles
    profiles = {
        'Profile A (Force Protection)': {'W_E': 0.45, 'W_P': 0.15, 'W_T': 0.20, 'W_F': 0.20},
        'Profile B (Offense)': {'W_E': 0.15, 'W_P': 0.45, 'W_T': 0.30, 'W_F': 0.10},
        'Profile C (Logistics)': {'W_E': 0.35, 'W_P': 0.10, 'W_T': 0.10, 'W_F': 0.45},
        'Profile D (Neutral)': {'W_E': 0.25, 'W_P': 0.25, 'W_T': 0.25, 'W_F': 0.25}
    }

    # 6. Calculate Final MES Scores
    for profile, w in profiles.items():
        means_df[profile] = (
                (w['W_E'] * means_df['Norm_Exposure']) +
                (w['W_P'] * means_df['Norm_Potency']) +
                (w['W_T'] * means_df['Norm_Time']) +
                (w['W_F'] * means_df['Norm_Fuel'])
        ).round(3)

    # Save to CSV for plotting
    out_file = os.path.join(out_dir, "MES_Results.csv")
    means_df.to_csv(out_file, index=False)
    print("MES computations saved to {}\n".format(out_file))  # F-String removed

    # --- 7. TERMINAL ASCII TABLE OUTPUT ---
    print("=" * 75)
    print("MISSION EFFECTIVENESS SCORES (MES)")
    print("=" * 75)

    # Print Header
    print("{:<10} | {:<12} | {:<12} | {:<12} | {:<12}".format(
        "Scenario", "Profile A", "Profile B", "Profile C", "Profile D"
    ))
    print("-" * 75)

    # Print Rows
    for _, row in means_df.iterrows():
        print("{:<10} | {:<12.3f} | {:<12.3f} | {:<12.3f} | {:<12.3f}".format(
            "Scenario {}".format(int(row['Scenario'])),
            row['Profile A (Force Protection)'],
            row['Profile B (Offense)'],
            row['Profile C (Logistics)'],
            row['Profile D (Neutral)']
        ))
    print("=" * 75 + "\n")


if __name__ == "__main__":
    calculate_mes()
