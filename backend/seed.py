"""Load master data and the sample activity history from backend/seed_data.

    python -m backend.seed           # seed an empty database
    python -m backend.seed --reset   # drop everything and seed again

Sample activity rows are pushed through the real calculation engine rather
than inserted with pre-computed numbers, so the seed itself exercises the
"pick the factor valid on the activity date" logic.
"""
import argparse
import csv
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend import config
from backend.models import Activity, BusinessMetric, EmissionFactor, EmissionRecord
from backend.services import audit
from backend.services.emissions import create_emission_record


def _rows(filename: str) -> list[dict]:
    with open(config.SEED_DATA_DIR / filename, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _date_or_none(value: str) -> date | None:
    return date.fromisoformat(value) if value else None


def seed_database(db: Session) -> bool:
    """Seed only if the database is empty. Returns True when data was loaded."""
    if db.scalar(select(func.count()).select_from(Activity)):
        return False

    activities = {}
    for row in _rows("activities.csv"):
        activity = Activity(
            code=row["code"],
            name=row["name"],
            scope=int(row["scope"]),
            category=row["category"],
            unit=row["unit"],
            description=row["description"] or None,
        )
        db.add(activity)
        activities[activity.code] = activity
    db.flush()

    for row in _rows("emission_factors.csv"):
        db.add(EmissionFactor(
            activity=activities[row["activity_code"]],
            version=int(row["version"]),
            co2e_per_unit=float(row["co2e_per_unit"]),
            unit=row["unit"],
            source=row["source"],
            valid_from=date.fromisoformat(row["valid_from"]),
            valid_to=_date_or_none(row["valid_to"]),
            notes=row["notes"] or None,
        ))
    db.flush()

    for row in _rows("business_metrics.csv"):
        db.add(BusinessMetric(
            metric_date=date.fromisoformat(row["metric_date"]),
            metric_name=row["metric_name"],
            value=float(row["value"]),
            unit=row["unit"],
            aggregation=row["aggregation"],
        ))

    for row in _rows("activity_data.csv"):
        create_emission_record(
            db,
            activity=activities[row["activity_code"]],
            activity_date=date.fromisoformat(row["activity_date"]),
            quantity=float(row["quantity"]),
            facility=row["facility"] or None,
            notes=row["notes"] or None,
            entered_by="seed",
            source="seed",
            audit_trail=False,  # the audit log is for human changes
        )
    db.flush()

    audit.record_change(
        db,
        entity_type="database",
        entity_id=0,
        action="SEED",
        changed_by="system",
        reason="Initial load of master data and sample activity history",
        new_value={
            "activities": len(activities),
            "emission_factors": db.scalar(select(func.count()).select_from(EmissionFactor)),
            "business_metrics": db.scalar(select(func.count()).select_from(BusinessMetric)),
            "emission_records": db.scalar(select(func.count()).select_from(EmissionRecord)),
        },
    )
    db.commit()
    return True


def main() -> None:
    from backend.database import SessionLocal, create_tables, drop_tables

    parser = argparse.ArgumentParser(description="Seed the CarbonTrack database.")
    parser.add_argument("--reset", action="store_true", help="drop all tables before seeding")
    args = parser.parse_args()

    if args.reset:
        drop_tables()
    create_tables()
    with SessionLocal() as db:
        loaded = seed_database(db)
        if loaded:
            counts = {
                model.__tablename__: db.scalar(select(func.count()).select_from(model))
                for model in (Activity, EmissionFactor, BusinessMetric, EmissionRecord)
            }
            print("Seeded:", ", ".join(f"{n} {t}" for t, n in counts.items()))
        else:
            print("Database already has data - nothing to do (use --reset to start over).")


if __name__ == "__main__":
    main()
