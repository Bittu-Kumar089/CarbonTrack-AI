
import pandas as pd
from pathlib import Path

# File locations
INPUT_FILE = Path("data/raw/GHG Sheet.xlsx")
OUTPUT_DIR = Path("data/processed")

# Create output folder if it doesn't exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Load company workbook
sheets = pd.read_excel(INPUT_FILE, sheet_name=None)

processed_datasets = []

for sheet_name, df in sheets.items():

    print(f"\nProcessing {sheet_name}...")

    # Make a copy to protect original data
    clean_df = df.copy()

    # Standardize column names
    clean_df.columns = (
        clean_df.columns
        .str.strip()
        .str.lower()
        .str.replace(r"[^a-z0-9]+", "_", regex=True)
        .str.strip("_")
    )

    # Clean text columns without changing missing values
    text_columns = clean_df.select_dtypes(
        include=["object", "str"]
    ).columns

    for col in text_columns:
        clean_df[col] = clean_df[col].map(
            lambda x: x.strip() if isinstance(x, str) else x
        )

    # Convert empty strings to missing values
    clean_df = clean_df.replace(r"^\s*$", pd.NA, regex=True)

    # Add scope identifier
    clean_df.insert(0, "scope", sheet_name)

    # Export individual cleaned dataset
    output_file = OUTPUT_DIR / f"{sheet_name.lower().replace(' ', '_')}.csv"

    clean_df.to_csv(
        output_file,
        index=False,
        encoding="utf-8-sig"
    )

    processed_datasets.append(clean_df)

    print("Records:", len(clean_df))
    print("Columns:", len(clean_df.columns))
    print("Saved:", output_file)

# Combine all scopes
combined_df = pd.concat(
    processed_datasets,
    ignore_index=True,
    sort=False
)

combined_file = OUTPUT_DIR / "all_emissions.csv"

combined_df.to_csv(
    combined_file,
    index=False,
    encoding="utf-8-sig"
)

print("\n" + "=" * 55)
print("DATA CLEANING COMPLETED")
print("=" * 55)

print("Total records:", len(combined_df))
print("Total columns:", len(combined_df.columns))
print("Scope distribution:")
print(combined_df["scope"].value_counts())

print("\nGenerated files:")
print("1. scope_1.csv")
print("2. scope_2.csv")
print("3. scope_3.csv")
print("4. all_emissions.csv")
