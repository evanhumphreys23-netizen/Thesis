# run_analytics.py
import subprocess
import sys
import os


def run_script(script_name):
    """Executes a Python script as a subprocess and monitors for errors."""
    print(f"\n{'=' * 60}")
    print(f"Executing Phase: {script_name}")
    print(f"{'=' * 60}")

    if not os.path.exists(script_name):
        print(f"CRITICAL ERROR: Could not find '{script_name}' in the current directory.")
        sys.exit(1)

    try:
        # sys.executable ensures we use the exact same Python interpreter running this script
        subprocess.run([sys.executable, script_name], check=True)
    except subprocess.CalledProcessError as e:
        print(f"\nCRITICAL ERROR: {script_name} failed with exit code {e.returncode}.")
        print("Halting analytics pipeline.")
        sys.exit(1)


if __name__ == "__main__":
    print("Initializing TRADES Post-Processing Analytics Pipeline...\n")

    # Define the strict execution order required for the data flow
    pipeline_sequence = [
        # "data_pipeline.py",  # Ingests raw CSVs, outputs Master_Summary_Matrix.csv
        "mes_calculator.py",  # Reads Matrix, outputs MES_Results.csv
        "generate_tables.py"  # Reads both CSVs, generates all plots and LaTeX tables
    ]

    for script in pipeline_sequence:
        run_script(script)

    print(f"\n{'=' * 60}")
    print("PIPELINE COMPLETE.")
    print("All LaTeX tables printed to console. All figures saved to '/figs'.")
    print(f"{'=' * 60}\n")
