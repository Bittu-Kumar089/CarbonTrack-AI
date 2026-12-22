
import pandas as pd

from decimal import Decimal
from pathlib import Path

from backend.database import SessionLocal
from backend.models import EmissionFactor, EmissionRecord

DATA_DIR = Path("data/processed")
SOURCE_FILE = "GHG Sheet.xlsx"


def to_decimal(value):
    """Convert a valid numeric value without changing missing values."""
    if pd.isna(value):
        return None
    return Decimal(str(value))


def import_data():
    db = SessionLocal()

    try:
        # Prevent duplicate imports
        existing = db.query(EmissionRecord).count()

        if existing > 0:
            print(
                f"Import stopped: database already contains "
                f"{existing} emission records."
            )
            print("No existing records were changed.")
            return

        total_imported = 0

        # Scope-specific mapping
        configurations = {
            "Scope 1": {
                "file": "scope_1.csv",
                "activity": "material",
                "quantity": "q1_quantity",
                "activity_unit": "unit_of_material",
                "factor": "emission_factor",
                "factor_unit": "unit_of_emission_factor",
                "reported": "ghg_emission_tco2",
                "period": "year_timeline",
                "location": "location_plant",
                "source": "data_source_for_emission_factor",
            },
            "Scope 2": {
                "file": "scope_2.csv",
                "activity": "energy_type",
                "quantity": "energy_consumed",
                "activity_unit": "unit",
                "factor": "emission_factor_tco_unit",
                "factor_unit": None,
                "reported": "scope_2_emissions_tco",
                "period": "quarter",
                "location": "location_plant",
                "source": "grid_emission_factor_source",
            },
            "Scope 3": {
                "file": "scope_3.csv",
                "activity": "activity_description",
                "quantity": "quantity",
                "activity_unit": "unit_of_activity",
                "factor": "emission_factor_tco2_unit",
                "factor_unit": None,
                "reported": "scope_3_emissions_tco2",
                "period": "month",
                "location": None,
                "source": "emission_factor_source",
            },
        }

        for scope, config in configurations.items():

            print(f"\nImporting {scope}...")

            df = pd.read_csv(DATA_DIR / config["file"])

            for index, row in df.iterrows():

                quantity = to_decimal(row[config["quantity"]])
                factor_value = to_decimal(row[config["factor"]])
                reported = to_decimal(row[config["reported"]])

                activity_unit = row[config["activity_unit"]]
                activity_name = row[config["activity"]]

                if pd.isna(quantity) or pd.isna(factor_value):
                    raise ValueError(
                        f"Missing quantity or factor in "
                        f"{scope}, source row {index + 2}"
                    )

                if pd.isna(activity_unit) or pd.isna(activity_name):
                    raise ValueError(
                        f"Missing activity or unit in "
                        f"{scope}, source row {index + 2}"
                    )

                # Resolve factor unit from the original dataset
                if config["factor_unit"]:
                    factor_unit = row[config["factor_unit"]]
                elif scope == "Scope 2":
                    factor_unit = "tCO2/unit (source column)"
                else:
                    factor_unit = "tCO2/unit (source column)"

                source = row[config["source"]]

                if pd.isna(source):
                    source = None

                # Create a factor entry linked to this source record.
                factor = EmissionFactor(
                    scope=scope,
                    activity_name=str(activity_name),
                    activity_unit=str(activity_unit),
                    factor_value=factor_value,
                    factor_unit=str(factor_unit),
                    source=source,
                )

                db.add(factor)
                db.flush()

                location = None

                if config["location"]:
                    location_value = row[config["location"]]
                    if not pd.isna(location_value):
                        location = str(location_value)

                period = row[config["period"]]

                if pd.isna(period):
                    period = None
                else:
                    period = str(period)

                record = EmissionRecord(
                    scope=scope,
                    activity_name=str(activity_name),
                    quantity=quantity,
                    activity_unit=str(activity_unit),
                    emission_factor_id=factor.id,
                    factor_value_snapshot=factor_value,
                    factor_unit_snapshot=str(factor_unit),
                    reported_emissions_tco2=reported,
                    calculated_emissions_tco2=None,
                    period_label=period,
                    activity_date=None,
                    location=location,
                    source_file=SOURCE_FILE,
                    source_sheet=scope,
                    source_row=index + 2,
                    status="imported",
                )

                db.add(record)
                total_imported += 1

            print(f"{scope}: {len(df)} records processed")

        db.commit()

        print("\n" + "=" * 50)
        print("DATA IMPORT COMPLETED")
        print("Total records imported:", total_imported)
        print("=" * 50)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    import_data()
