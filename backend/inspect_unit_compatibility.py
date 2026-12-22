import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import func

from backend.database import SessionLocal
from backend.models import EmissionRecord

db = SessionLocal()

try:
    results = (
        db.query(
            EmissionRecord.scope,
            EmissionRecord.activity_unit,
            EmissionRecord.factor_unit_snapshot,
            func.count(EmissionRecord.id)
        )
        .group_by(
            EmissionRecord.scope,
            EmissionRecord.activity_unit,
            EmissionRecord.factor_unit_snapshot
        )
        .order_by(EmissionRecord.scope)
        .all()
    )

    print("=" * 75)
    print("ACTIVITY UNIT AND EMISSION FACTOR COMPATIBILITY")
    print("=" * 75)

    for scope, activity_unit, factor_unit, count in results:
        print(f"\nScope: {scope}")
        print(f"Activity unit: {activity_unit}")
        print(f"Factor unit: {factor_unit}")
        print(f"Records: {count}")

finally:
    db.close()
