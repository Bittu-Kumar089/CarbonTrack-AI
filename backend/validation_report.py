
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FILE = Path("data/raw/GHG Sheet.xlsx")
OUTPUT = Path("data/processed/validation_report.csv")

results = []

# Scope 1
df = pd.read_excel(FILE, sheet_name="Scope 1")

for _, row in df.iterrows():
    calculated = row["Q1 Quantity"] * row["Emission Factor"]
    difference = calculated - row["GHG Emission (tCO2)"]

    activity_unit = str(row["Unit of Material"]).strip()
    factor_unit = str(row["Unit of Emission Factor"]).strip()

    expected_units = {
        "tonnes": "tCO2/t",
        "KL": "tCO2/KL",
        "Nm3": "tCO2/Nm3",
    }

    unit_status = (
        "CONSISTENT"
        if expected_units.get(activity_unit) == factor_unit
        else "REVIEW_REQUIRED"
    )

    results.append({
        "scope": "Scope 1",
        "activity": row["Material"],
        "activity_unit": activity_unit,
        "factor_unit": factor_unit,
        "reported_emissions": row["GHG Emission (tCO2)"],
        "calculated_emissions": calculated,
        "difference": difference,
        "arithmetic_status": (
            "PASS" if abs(difference) < 0.01 else "FAIL"
        ),
        "unit_status": unit_status,
    })

# Scope 2
df = pd.read_excel(FILE, sheet_name="Scope 2")

for _, row in df.iterrows():
    calculated = (
        row["Energy Consumed"] *
        row["Emission Factor (tCO₂/unit)"]
    )
    difference = calculated - row["Scope 2 Emissions (tCO₂)"]

    results.append({
        "scope": "Scope 2",
        "activity": row["Energy Type"],
        "activity_unit": row["Unit"],
        "factor_unit": "tCO2/unit (source label)",
        "reported_emissions": row["Scope 2 Emissions (tCO₂)"],
        "calculated_emissions": calculated,
        "difference": difference,
        "arithmetic_status": (
            "PASS" if abs(difference) < 0.01 else "FAIL"
        ),
        "unit_status": "REVIEW_SOURCE_UNIT_LABEL",
    })

# Scope 3
df = pd.read_excel(FILE, sheet_name="Scope 3")

for _, row in df.iterrows():
    calculated = (
        row["Quantity"] *
        row["Emission Factor (tCO2/unit)"]
    )
    difference = calculated - row["Scope 3 Emissions (tCO2)"]

    results.append({
        "scope": "Scope 3",
        "activity": row["Activity Description"],
        "activity_unit": row["Unit of Activity"],
        "factor_unit": "tCO2/unit (source label)",
        "reported_emissions": row["Scope 3 Emissions (tCO2)"],
        "calculated_emissions": calculated,
        "difference": difference,
        "arithmetic_status": (
            "PASS" if abs(difference) < 0.01 else "FAIL"
        ),
        "unit_status": "REVIEW_SOURCE_UNIT_LABEL",
    })

report = pd.DataFrame(results)
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
report.to_csv(OUTPUT, index=False)

print("\nVALIDATION SUMMARY")
print("Total records:", len(report))
print("\nArithmetic status:")
print(report["arithmetic_status"].value_counts())
print("\nUnit review status:")
print(report["unit_status"].value_counts())
print("\nReport saved to:", OUTPUT)
