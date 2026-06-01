# logger.py
"""
Telemetry Logging and Persistence
-----------------------------------------------------
This module handles the recording of simulation state data. It buffers
time-step data in memory and writes to CSV upon completion.

Key Features:
- Standardized data schemas for post-run analysis tools (MATLAB/Python Pandas).
- Captures kinematic states, combat probabilities, and logistical fuel costs.

Context: Naval Postgraduate School - Thesis Research
"""

from __future__ import print_function
import csv
import os


class DataLogger(object):

    """
    Manages the collection and disk persistence of simulation telemetry.
    """

    def __init__(self, filename="thesis_data.csv"):
        """
        Initializes the logger with a specified output filename and defined schema.
        """
        self.filename = filename
        self.data = []

        # CSV Schema Definition
        self.header = [
            "Time", "USV_ID", "X", "Y", "Heading", "Speed",
            "Surge_Err", "XTE", "Psi_Err",
            "F_Attract", "F_Repulse_Fleet", "F_Repulse_Hostile",
            "X_FORCE_MAG", "Y_FORCE_MAG", "Force_Mag", "TCPA", "RCPA", "BCPA",
            "Exposure_Time", "AA_Ph", "AA_Dist", "AA_Speed", "Fuel_Burn",
            "AA_Shot_Fired", "AA_Target_Hit"
        ]

    def log_step(self, time, usv, surge_err=0.0, xte=0.0, psi_err=0.0, fx_mag=0.0, fy_mag=0.0, force_mag=0.0,
                 f_attract=0.0, f_rep_fleet=0.0, f_rep_hostile=0.0, tcpa=0.0,
                 rcpa=0.0, bcpa=0.0, exposure_time=0.0, aa_ph=0.0, aa_dist=0.0, aa_speed=0.0, fuel_burn=0.0,
                 aa_shot_fired=0.0, aa_target_hit=0.0):
        """
        Buffers a single time-step of data for one agent.
        """
        row = [
            time, usv.id,
            round(usv.x, 3), round(usv.y, 3),
            round(usv.psi, 3), round(usv.speed, 3),
            round(surge_err, 3), round(xte, 3),
            round(psi_err, 3),
            round(f_attract, 3), round(f_rep_fleet, 3),
            round(f_rep_hostile, 3), round(fx_mag, 3),
            round(fy_mag, 3), round(force_mag, 3),
            round(tcpa, 2), round(rcpa, 2), round(bcpa, 2),
            round(exposure_time, 3),
            round(aa_ph, 3), round(aa_dist, 3), round(aa_speed, 3),
            round(fuel_burn, 2), aa_shot_fired, aa_target_hit
        ]
        self.data.append(row)

    def save_to_file(self):
        """
        Flushes all buffered data rows to a CSV file on disk.
        """
        output_dir = r'C:\Users\evanh\Desktop\Military_Career_Stuffs\NPS_Classes\Thesis\Thesis_Code\Results'

        # Safety Check: Ensure the directory actually exists before saving
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            print(f"Created missing directory: {output_dir}")
        filepath = os.path.join(output_dir, self.filename)
        print("Saving data to {}...".format(filepath))
        with open(filepath, "w", newline='') as f:
            writer = csv.writer(f)
            writer.writerow(self.header)
            writer.writerows(self.data)
        print("Data saved successfully.")
