
import pandas as pd

# Excel file path
file_path = "data/raw/GHG Sheet.xlsx"

# Load all sheets
sheets = pd.read_excel(file_path, sheet_name=None)

for sheet_name, df in sheets.items():

    print("\n" + "=" * 60)
    print(f"DATASET: {sheet_name}")
    print("=" * 60)

    # Dataset dimensions
    print("\n1. Dataset Shape:")
    print(df.shape)

    # Column names
    print("\n2. Column Names:")
    print(df.columns.tolist())

    # Data types
    print("\n3. Data Types:")
    print(df.dtypes)

    # Missing values
    print("\n4. Missing Values:")
    print(df.isnull().sum())

    # Duplicate records
    print("\n5. Duplicate Records:")
    print(df.duplicated().sum())

    # First five records
    print("\n6. First Five Records:")
    print(df.head())

    # Statistical summary
    print("\n7. Statistical Summary:")
    print(df.describe(include="all").to_string())

print("\nDATA INSPECTION COMPLETED!")
