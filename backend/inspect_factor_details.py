import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.database import SessionLocal
from backend.models import EmissionRecord

db = SessionLocal()

try:
    records = (
        db.query(EmissionRecord)
        .order_by(
            EmissionRecord.scope,
            EmissionRecord.source_sheet,
            EmissionRecord.source_row
        )
        .all()
    )

    print("=" * 100)
    print("INDIVIDUAL EMISSION FACTOR DETAILS")
    print("=" * 100)

    for record in records:
        print("-" * 100)
        print(f"Scope          : {record.scope}")
        print(f"Activity       : {record.activity_name}")
        print(f"Quantity       : {record.quantity}")
        print(f"Activity Unit  : {record.activity_unit}")
        print(f"Factor Value   : {record.factor_value_snapshot}")
        print(f"Factor Unit    : {record.factor_unit_snapshot}")
        print(f"Reported CO2   : {record.reported_emissions_tco2}")
        print(f"Calculated CO2 : {record.calculated_emissions_tco2}")
        print(f"Source Sheet   : {record.source_sheet}")
        print(f"Source Row     : {record.source_row}")

finally:
    db.close()