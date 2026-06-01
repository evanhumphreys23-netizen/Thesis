import os
import glob
import pandas as pd
import numpy as np
from unittest.mock import patch
import time
import traceback
import optuna

import config
import main

import importlib

importlib.reload(config)
importlib.reload(main)


class BayesianAutotuner:
    def __init__(self):
        # Ensure this matches the output directory defined in your logger.py
        self.results_dir = r"C:\Users\evanh\Desktop\Military_Career_Stuffs\NPS_Classes\Thesis\Thesis_Code\Results"

    def purge_old_results(self):
        """SAFETY 1: Clears the results directory of old CSVs to prevent stale reads."""
        print(f"Pre-flight check: Purging old CSV files in {self.results_dir}...")
        files = glob.glob(os.path.join(self.results_dir, '*.csv'))
        for f in files:
            try:
                os.remove(f)
            except Exception:
                pass
        print(f"Successfully purged directory.\n")

    def calculate_cost(self, csv_filepath):
        """Calculates the normalized fitness score with NaN/Inf protections."""
        try:
            df = pd.read_csv(csv_filepath)
            follower_df = df[df['USV_ID'] == 2]

            if follower_df.empty:
                return float('inf')

            # SAFETY 2: Check for math explosions (NaN or Inf)
            if follower_df.isnull().values.any() or np.isinf(follower_df['Psi_Err']).any():
                return float('inf')

            rmse_psi = np.sqrt((follower_df['Psi_Err'] ** 2).mean())
            rmse_surge = np.sqrt((follower_df['Surge_Err'] ** 2).mean())

            PSI_MAX = np.pi
            SURGE_MAX = 10.0

            # Normalized cost function
            total_cost = (rmse_psi / PSI_MAX) * 0.7 + (rmse_surge / SURGE_MAX) * 0.3
            return total_cost

        except Exception as e:
            return float('inf')

    def get_latest_csv(self):
        """Finds the most recently generated CSV file in the results folder."""
        list_of_files = glob.glob(os.path.join(self.results_dir, '*.csv'))
        if not list_of_files:
            return None
        return max(list_of_files, key=os.path.getctime)

    def objective(self, trial):
        """The function that Optuna attempts to minimize."""

        # 1. OPTIMIZATION SPACE (Forced to +/- 0.05 increments)
        # Optuna intelligently suggests values within these ranges based on past successes
        params = {
            'ENGINE_TAU': trial.suggest_float('ENGINE_TAU', 1.2, 1.5, step=0.01),
            'RUDDER_TAU': trial.suggest_float('RUDDER_TAU', 0.5, 0.8, step=0.01),
            'K_HEAD_P': trial.suggest_float('K_HEAD_P', 0.2, 0.6, step=0.01),
            'K_HEAD_D': trial.suggest_float('K_HEAD_D', 0.1, 0.4, step=0.01),
            'K_SURGE_P': trial.suggest_float('K_SURGE_P', 0.1, 0.5, step=0.01),
            'K_SURGE_D': trial.suggest_float('K_SURGE_D', 0.3, 0.7, step=0.01),
            'APF_FOLLOWER_GAIN': trial.suggest_float('APF_FOLLOWER_GAIN', 1.3, 1.8, step=0.01),
            'K_ALIGN': trial.suggest_float('K_ALIGN', 0.5, 2.5, step=0.05),
            'ALIGN_DECAY': trial.suggest_float('ALIGN_DECAY', 0.05, 0.5, step=0.05)
        }

        # 2. Inject parameters dynamically into the config module
        for key, val in params.items():
            setattr(config, key, val)

        # 3. Execute Simulation silently (B1 Scenario)
        try:
            with patch('builtins.input', side_effect=['1', '0', 'N', 'N']):
                main.main()
        except Exception:
            # If the simulation crashes, return infinity so Optuna learns this is a bad region
            return float('inf')

            # 4. Evaluate Cost
        time.sleep(0.2)  # Allow OS file lock to release
        latest_file = self.get_latest_csv()

        if not latest_file:
            return float('inf')

        cost = self.calculate_cost(latest_file)

        # 5. Post-Run Cleanup: Delete the CSV to prevent storage inflation
        try:
            os.remove(latest_file)
        except Exception:
            pass

        return cost


if __name__ == "__main__":
    tuner = BayesianAutotuner()
    tuner.purge_old_results()

    # Create the Optuna Study
    # 'minimize' tells the algorithm we want the lowest possible cost
    study = optuna.create_study(direction='minimize', study_name="USV_Fleet_Optimization")

    # Run the Bayesian Optimization
    # 200 trials is usually the "sweet spot" for a 7-dimensional problem
    print("Starting Bayesian Optimization via Optuna...")
    study.optimize(tuner.objective, n_trials=200)

    # Export the entire trial history to a CSV
    df_results = study.trials_dataframe()
    df_results.to_csv("Bayesian_Tuning_History.csv", index=False)

    # Print the absolute best results
    print("\n" + "=" * 50)
    print("BAYESIAN OPTIMIZATION COMPLETE")
    print("=" * 50)
    print(f"Best Normalized Cost Achieved: {study.best_value:.4f}")
    print("Optimal Parameter Combination:")
    for key, value in study.best_params.items():
        print(f"  {key}: {value:.2f}")
    print("\nFull trial history saved to 'Bayesian_Tuning_History.csv'")