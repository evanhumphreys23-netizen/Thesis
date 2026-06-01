import pandas as pd

# Load the raw data
df = pd.read_csv("Processed_Data/Master_Summary_Matrix.csv")

# Extract the first 5 rows for EACH scenario
sample_df = df.groupby('Scenario').head(5)

# Rename the columns to save horizontal space in LaTeX
rename_dict = {
    'Approach_Angle': 'Angle',
    'Iteration': 'Iter',
    'USV1_Transit_Time_sec': 'U1 TT (s)',
    'USV1_Fuel_Burned_kg': 'U1 Fuel (kg)',
    'USV1_WEZ_Exposure_sec': 'U1 Exp (s)',
    'USV2_Transit_Time_sec': 'U2 TT (s)',
    'USV2_Fuel_Burned_kg': 'U2 Fuel (kg)',
    'USV2_WEZ_Exposure_sec': 'U2 Exp (s)',
    'USV3_Transit_Time_sec': 'U3 TT (s)',
    'USV3_Fuel_Burned_kg': 'U3 Fuel (kg)',
    'USV3_WEZ_Exposure_sec': 'U3 Exp (s)',
    'USV4_Transit_Time_sec': 'U4 TT (s)',
    'USV4_Fuel_Burned_kg': 'U4 Fuel (kg)',
    'USV4_WEZ_Exposure_sec': 'U4 Exp (s)'
}
sample_df = sample_df.rename(columns=rename_dict)

# Generate the LaTeX string
latex_table = sample_df.to_latex(index=False, float_format="%.2f")
print(latex_table)