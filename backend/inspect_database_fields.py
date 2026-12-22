
import pandas as pd

FILE = "data/processed/all_emissions.csv"

df = pd.read_csv(FILE)

print("=" * 60)
print("CARBONTRACK AI - DATABASE FIELD INSPECTION")
print("=" * 60)

print("\n1. AVAILABLE COLUMNS")
for column in df.columns:
    print("-", column)

print("\n2. SCOPE-WISE DATA AVAILABILITY")
for scope in df["scope"].unique():
    scope_df = df[df["scope"] == scope]
    available = scope_df.notna().sum()

    print(f"\n{scope}:")
    print("Records:", len(scope_df))
    print(available[available > 0].to_string())

print("\n3. EMISSION FACTOR AND UNIT DETAILS")
for scope in df["scope"].unique():
    scope_df = df[df["scope"] == scope]
    print(f"\n{scope}:")

    relevant_columns = [
        col for col in scope_df.columns
        if "factor" in col or "unit" in col
    ]

    for col in relevant_columns:
        values = scope_df[col].dropna().unique()
        print(f"{col}: {values[:20]}")

print("\n4. AVAILABLE TIME/PERIOD FIELDS")
for col in df.columns:
    if any(word in col for word in
           ["year", "timeline", "quarter", "month", "date"]):
        print(f"\n{col}:")
        print(df[col].dropna().unique()[:20])

print("\nINSPECTION COMPLETED")
