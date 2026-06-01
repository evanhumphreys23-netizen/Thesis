import os
import glob
import pandas as pd
import numpy as np

import config


class DataPipeline:
    def __init__(self, raw_data_dir="Results", output_dir="Processed_Data"):
        """
        Initializes the pipeline, setting up directories for ingestion and export.
        """
        self.raw_data_dir = raw_data_dir
        self.output_dir = output_dir

        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

        # Dictionary to hold the full time-series data for every individual run
        # Key: Run_ID (string), Value: Pandas DataFrame
        self.telemetry_data = {}

        # List to hold the extracted summary metrics for each run
        self.summary_metrics = []

    def parse_filename(self, filename):

        """
        Extracts variables from filenames like 'E2_090_Run17.csv' or 'B1_090.csv'
        and maps the string scenario to an integer (1-6) for downstream MAUT math.
        """
        base_name = os.path.basename(filename).replace('.csv', '')
        parts = base_name.split('_')

        # Map the string labels from main.py back to our Scenario 1-6 integers
        scenario_map = {'B1': 1, 'B2': 2, 'E1': 3, 'E2': 4, 'E3': 5, 'E4': 6}

        try:
            scen_str = parts[0].upper()
            scenario = scenario_map.get(scen_str, 0)
            angle = int(parts[1])

            # Check if this is a Monte Carlo run (has 'RunXX' appended)
            if len(parts) > 2:
                iteration = int(parts[2].replace('Run', ''))
            else:
                iteration = 1  # Baseline deterministic run

            run_id = base_name
        except Exception as e:
            print(f"Error parsing filename {base_name}: {e}")
            scenario, angle, iteration = 0, 0, 0
            run_id = base_name

        return run_id, scenario, angle, iteration

    def process_all_runs(self):
        """
        Finds all CSVs, loads them, and extracts the terminal metrics.
        """
        # Find all CSV files in the Results directory
        search_pattern = os.path.join(self.raw_data_dir, "*.csv")
        file_list = glob.glob(search_pattern)

        print(f"Found {len(file_list)} CSV files. Expected: 984 files."
              f"Beginning processing...")

        for file_path in file_list:
            run_id, scenario, angle, iteration = self.parse_filename(file_path)

            # 1. Load the raw data into a Pandas DataFrame (which uses NumPy under the hood)
            df = pd.read_csv(file_path)

            # Store the full time-series data in our dictionary for later trajectory plotting
            self.telemetry_data[run_id] = df

            # 2. Extract the terminal Summary Metrics for Chapter 4 Analysis
            # (Adjust the column names below to match your actual logger.py headers)

            # Transit Time: The final time step logged specifically for the Leader (USV_ID 1)
            leader_df = df[df['USV_ID'] == 1]
            total_time = leader_df['Time'].max() if not leader_df.empty else df['Time'].max()

            # Fuel Burned: Maximum fuel burned by any single platform EXCEPT the AA USV (USV_ID != 4)
            # --- 3. EXTRACT THE RAW METRICS FOR ALL USVs ---

            run_summary = {
                'Run_ID': run_id,
                'Scenario': scenario,
                'Approach_Angle': angle,
                'Iteration': iteration
            }

            # Loop through all 4 expected USV IDs
            for usv_id in [1, 2, 3, 4]:
                usv_df = df[df['USV_ID'] == usv_id]

                if not usv_df.empty:
                    # Transit Time is simply the final logged time for this specific USV
                    run_summary['USV{}_Transit_Time_sec'.format(usv_id)] = usv_df['Time'].max()

                    # Maximum Fuel Burned for this specific USV
                    if 'Fuel_Burn' in df.columns:
                        run_summary['USV{}_Fuel_Burned_kg'.format(usv_id)] = usv_df['Fuel_Burn'].max()
                    else:
                        run_summary['USV{}_Fuel_Burned_kg'.format(usv_id)] = np.nan

                    # Maximum WEZ Exposure for this specific USV
                    if 'Exposure_Time' in df.columns:
                        run_summary['USV{}_WEZ_Exposure_sec'.format(usv_id)] = usv_df['Exposure_Time'].max()
                    else:
                        run_summary['USV{}_WEZ_Exposure_sec'.format(usv_id)] = np.nan
                else:
                    # Failsafe if a USV is missing from the log
                    run_summary['USV{}_Transit_Time_sec'.format(usv_id)] = np.nan
                    run_summary['USV{}_Fuel_Burned_kg'.format(usv_id)] = np.nan
                    run_summary['USV{}_WEZ_Exposure_sec'.format(usv_id)] = np.nan

            self.summary_metrics.append(run_summary)
        print("Data ingestion complete.")

    def export_summary_matrix(self):
        """
        Converts the summary list into a master DataFrame and saves it.
        This is the file you will load to generate your thesis plots!
        """
        summary_df = pd.DataFrame(self.summary_metrics)

        # Sort the data logically for easier reading
        summary_df = summary_df.sort_values(by=['Scenario', 'Approach_Angle', 'Iteration'])

        output_path = os.path.join(self.output_dir, "Master_Summary_Matrix.csv")
        summary_df.to_csv(output_path, index=False)

        print(f"\nMaster Summary Matrix saved to: {output_path}")
        print("\nData Preview:")
        print(summary_df.head())  # Prints the first 5 rows to your console so you can verify


# ==========================================
# Execution Block
# ==========================================
if __name__ == "__main__":
    # Ensure this points to the exact folder logger.py is saving to
    pipeline = DataPipeline(raw_data_dir="Results")
    pipeline.process_all_runs()
    pipeline.export_summary_matrix()