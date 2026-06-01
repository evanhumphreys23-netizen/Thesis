import os
import glob
import itertools
import pandas as pd
import numpy as np
from unittest.mock import patch
import time
import traceback

import config
import main

import importlib

importlib.reload(config)
importlib.reload(main)


class Autotuner:
    def __init__(self):
        # 1. Define the Parameter Sweep Arrays (Coarse Sweep)
        self.sweep_params = {
            'ENGINE_TAU': [1.5, 2.0],
            'RUDDER_TAU': [1.0, 1.5],
            'K_HEAD_P': [1.0, 1.5, 2.0],
            'K_HEAD_D': [0.2, 0.5, 0.8],
            'K_SURGE_P': [0.5, 1.0],
            'K_SURGE_D': [0.1, 0.3],
            'APF_FOLLOWER_GAIN': [1.0, 1.5]
        }

        # Ensure this matches the output directory defined in your logger.py
        self.results_dir = r"C:\Users\evanh\Desktop\Military_Career_Stuffs\NPS_Classes\Thesis\Thesis_Code\Results"
        self.tuning_log = []

    def purge_old_results(self):
        """SAFETY 1: Clears the results directory of old CSVs to prevent stale data reads."""
        print(f"Pre-flight check: Purging old CSV files in {self.results_dir}...")
        files = glob.glob(os.path.join(self.results_dir, '*.csv'))
        count = 0
        for f in files:
            try:
                os.remove(f)
                count += 1
            except Exception as e:
                print(f"  [Warning] Could not delete {f}: {e}")
        print(f"Successfully purged {count} old files.\n")

    def calculate_cost(self, csv_filepath):
        """Calculates the fitness score with NaN/Inf protections."""
        try:
            df = pd.read_csv(csv_filepath)
            follower_df = df[df['USV_ID'] == 2]

            if follower_df.empty:
                return float('inf'), 0, 0

            # SAFETY 2: Check for math explosions (NaN or Inf)
            if follower_df.isnull().values.any() or np.isinf(follower_df['Psi_Err']).any():
                print("  [Warning] Math instability detected (NaN/Inf) in output. Penalizing run.")
                return float('inf'), 0, 0

            rmse_psi = np.sqrt((follower_df['Psi_Err'] ** 2).mean())
            rmse_surge = np.sqrt((follower_df['Surge_Err'] ** 2).mean())

            PSI_MAX = np.pi
            SURGE_MAX = 10.0

            total_cost = (rmse_psi / PSI_MAX) * 0.7 + (rmse_surge / SURGE_MAX) * 0.3
            return total_cost, rmse_psi, rmse_surge

        except Exception as e:
            print(f"  [Error] Failed to read or parse {csv_filepath}: {e}")
            return float('inf'), 0, 0

    def get_latest_csv(self):
        """Finds the most recently generated CSV file in the results folder."""
        list_of_files = glob.glob(os.path.join(self.results_dir, '*.csv'))
        if not list_of_files:
            return None
        return max(list_of_files, key=os.path.getctime)

    def run_sweep(self):
        self.purge_old_results()  # Run the pre-flight check

        keys, values = zip(*self.sweep_params.items())
        combinations = [dict(zip(keys, v)) for v in itertools.product(*values)]
        total_runs = len(combinations)

        print(f"Starting Parameter Sweep: {total_runs} combinations generated.\n")

        for i, params in enumerate(combinations):
            print(f"--- Run {i + 1}/{total_runs} ---")

            for key, val in params.items():
                setattr(config, key, val)
                print(f"{key}: {val}", end=" | ")
            print()

            # SAFETY 3: Wall-clock execution tracking
            run_start_time = time.time()

            try:
                # Execute simulation silently
                with patch('builtins.input', side_effect=['1', '0', 'N', 'N']):
                    main.main()
            except Exception as e:
                # Prevent a hidden syntax/logic error from quietly crashing the whole loop
                print(f"  [CRITICAL FAULT] Simulation crashed on this combination!")
                traceback.print_exc()  # Prints the exact line that failed
                continue

            run_duration = time.time() - run_start_time
            if run_duration > 15.0:  # Adjust threshold based on your normal run time
                print(f"  [Warning] Run took unusually long: {run_duration:.1f} seconds. Potential logic stall.")

            time.sleep(0.2)  # Lock release buffer
            latest_file = self.get_latest_csv()

            if latest_file:
                cost, r_psi, r_surge = self.calculate_cost(latest_file)

                run_result = params.copy()
                run_result.update({
                    'Total_Cost': cost,
                    'RMSE_Psi': r_psi,
                    'RMSE_Surge': r_surge,
                    'File': os.path.basename(latest_file)
                })
                self.tuning_log.append(run_result)
                print(f"Result -> Cost: {cost:.3f} (Psi_Err: {r_psi:.3f}, Surge_Err: {r_surge:.3f})\n")

                # Post-Run Cleanup: Prevent storage inflation
                try:
                    os.remove(latest_file)
                except Exception as e:
                    print(f"  [Warning] Could not delete {latest_file}: {e}")
            else:
                print("  [Error] No output file found. The simulation may have exited prematurely.")

        self.export_results()

    def export_results(self):
        """Saves the sweep results and identifies the optimal combination."""
        if not self.tuning_log:
            print("No results to export.")
            return

        df = pd.DataFrame(self.tuning_log)
        df = df.sort_values(by='Total_Cost', ascending=True)

        output_file = "Tuning_Sweep_Results.csv"
        df.to_csv(output_file, index=False)

        print("\n" + "=" * 50)
        print("SWEEP COMPLETE")
        print("=" * 50)
        print("OPTIMAL PARAMETER COMBINATION:")
        best = df.iloc[0]
        for key in self.sweep_params.keys():
            print(f"{key}: {best[key]}")
        print(f"\nMinimum Cost Achieved: {best['Total_Cost']:.3f}")
        print(f"Results saved to {output_file}")


if __name__ == "__main__":
    tuner = Autotuner()
    tuner.run_sweep()