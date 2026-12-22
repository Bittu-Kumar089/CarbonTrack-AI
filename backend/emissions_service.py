
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.database import SessionLocal
from backend.models import EmissionRecord


def calculate_emissions(record):
    """Calculate emissions without modifying the database."""

    quantity = record.quantity
    factor = record.factor_value_snapshot

    if quantity is None or factor is None:
        return {
            "calculated_emissions": None,
            "difference": None,
            "arithmetic_status": "NOT_CALCULATED",
            "unit_status": "REVIEW_REQUIRED",
        }

    calculated = float(quantity) * float(factor)

    reported = record.reported_emissions_tco2

    if reported is None:
        difference = None
        arithmetic_status = "NO_REPORTED_VALUE"
    else:
        difference = calculated - float(reported)
        arithmetic_status = (
            "PASS" if abs(difference) < 0.01 else "FAIL"
        )

    activity_unit = (record.activity_unit or "").strip()
    factor_unit = (record.factor_unit_snapshot or "").strip()

    # Only explicit matching Scope 1 labels are considered consistent.
    expected_units = {
        "tonnes": "tCO2/t",
        "KL": "tCO2/KL",
        "Nm3": "tCO2/Nm3",
    }

    if record.scope == "Scope 1":
        unit_status = (
            "CONSISTENT"
            if expected_units.get(activity_unit) == factor_unit
            else "REVIEW_REQUIRED"
        )
    else:
        # Scope 2 and 3 use a generic source factor-unit label.
        unit_status = "REVIEW_SOURCE_UNIT_LABEL"

    return {
        "calculated_emissions": calculated,
        "difference": difference,
        "arithmetic_status": arithmetic_status,
        "unit_status": unit_status,
    }


def main():
    session = SessionLocal()

    try:
        records = session.query(EmissionRecord).all()

        results = []

        for record in records:
            calculation = calculate_emissions(record)

            results.append({
                "record_id": record.id,
                "scope": record.scope,
                "activity": record.activity_name,
                "quantity": record.quantity,
                "activity_unit": record.activity_unit,
                "factor": record.factor_value_snapshot,
                "factor_unit": record.factor_unit_snapshot,
                "reported_emissions": record.reported_emissions_tco2,
                **calculation,
            })

        report = pd.DataFrame(results)

        output_path = Path("data/processed/database_calculation_report.csv")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        report.to_csv(output_path, index=False)

        print("\nEMISSIONS CALCULATION SUMMARY")
        print("Total records:", len(report))

        print("\nArithmetic status:")
        print(report["arithmetic_status"].value_counts())

        print("\nUnit review status:")
        print(report["unit_status"].value_counts())

        print("\nCalculated emissions total:",
              report["calculated_emissions"].sum())

        print("\nReport saved to:", output_path)

    finally:
        session.close()


if __name__ == "__main__":
    main()
