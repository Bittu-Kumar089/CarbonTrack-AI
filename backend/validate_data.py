
import pandas as pd

FILE_PATH = "data/raw/GHG Sheet.xlsx"

sheets = pd.read_excel(FILE_PATH, sheet_name=None)

print("=" * 65)
print("CARBONTRACK AI - DATA QUALITY VALIDATION")
print("=" * 65)

for name, df in sheets.items():

    print(f"\n\nDATASET: {name}")
    print("-" * 65)

    # 1. Negative numerical values
    numeric = df.select_dtypes(include="number")

    negative_counts = (numeric < 0).sum()
    print("\n1. Negative values:")
    print(negative_counts[negative_counts > 0])

    # 2. Percentage validation
    percentage_columns = [
        col for col in df.columns
        if "%" in col
    ]

    print("\n2. Percentage validation:")

    for col in percentage_columns:
        invalid = df[
            df[col].notna() &
            ((df[col] < 0) | (df[col] > 100))
        ]

        print(f"{col}: {len(invalid)} invalid records")

    # 3. Calculation consistency
    print("\n3. Emission calculation validation:")

    if name == "Scope 1":
        quantity_col = "Q1 Quantity"
        factor_col = "Emission Factor"
        emission_col = "GHG Emission (tCO2)"

    elif name == "Scope 2":
        quantity_col = "Energy Consumed"
        factor_col = "Emission Factor (tCO₂/unit)"
        emission_col = "Scope 2 Emissions (tCO₂)"

    else:
        quantity_col = "Quantity"
        factor_col = "Emission Factor (tCO2/unit)"
        emission_col = "Scope 3 Emissions (tCO2)"

    calculated = df[quantity_col] * df[factor_col]
    reported = df[emission_col]

    difference = (calculated - reported).abs()

    # Relative tolerance: 1% of reported emissions
    tolerance = reported.abs() * 0.01

    mismatches = difference > tolerance

    print("Records checked:", len(df))
    print("Records matching within 1% tolerance:",
          int((~mismatches).sum()))
    print("Potential mismatches:", int(mismatches.sum()))

    if mismatches.any():
        print("\nSample mismatches:")
        print(
            df.loc[
                mismatches,
                [quantity_col, factor_col, emission_col]
            ].head(5).to_string(index=False)
        )

    # 4. Missing optional fields
    print("\n4. Missing optional fields:")

    missing = df.isnull().sum()
    print(missing[missing > 0])

print("\n" + "=" * 65)
print("VALIDATION COMPLETED")
print("=" * 65)
