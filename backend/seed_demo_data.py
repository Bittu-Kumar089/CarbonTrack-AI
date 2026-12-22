
import os
from datetime import date
from decimal import Decimal

# Demo seeding must never target the company database.
demo_database = os.getenv(
    "DATABASE_URL",
    "sqlite:///./carbontrack_demo.db"
)

if "carbontrack_demo.db" not in demo_database:
    raise RuntimeError(
        "Safety check failed: demo seed script can only use "
        "carbontrack_demo.db. Company database was not touched."
    )

os.environ["DATABASE_URL"] = demo_database

from backend.database import SessionLocal, create_tables
from backend.models import EmissionFactor, EmissionRecord, BusinessMetric

DEMO_LOCATION = "DEMO ONLY - Illustrative Data"


def seed():
    create_tables()
    db = SessionLocal()

    try:
        existing = db.query(EmissionRecord).filter(
            EmissionRecord.location == DEMO_LOCATION
        ).count()

        if existing:
            print("Demo records already exist. No changes made.")
            return

        db.add(BusinessMetric(
            metric_name="Tons of Steel Produced",
            metric_value=Decimal("50000"),
            metric_unit="tonnes",
            period_label="FY2024-DEMO",
            metric_date=date(2024, 12, 31),
            location=DEMO_LOCATION
        ))

        annual_data = [
            ("Scope 1", 2023, 10000),
            ("Scope 1", 2024, 9000),
            ("Scope 2", 2023, 5000),
            ("Scope 2", 2024, 4500),
        ]

        for scope, year, emissions in annual_data:
            factor = EmissionFactor(
                scope=scope,
                activity_name="Illustrative Demo Activity",
                activity_unit="tonnes",
                factor_value=Decimal("1.0"),
                factor_unit="tCO2/tonne",
                source="Illustrative demo data - not verified",
                valid_from=date(year, 1, 1),
                valid_to=date(year, 12, 31)
            )
            db.add(factor)
            db.flush()

            db.add(EmissionRecord(
                scope=scope,
                activity_name="Illustrative Demo Activity",
                quantity=Decimal(str(emissions)),
                activity_unit="tonnes",
                emission_factor_id=factor.id,
                factor_value_snapshot=Decimal("1.0"),
                factor_unit_snapshot="tCO2/tonne",
                reported_emissions_tco2=Decimal(str(emissions)),
                calculated_emissions_tco2=Decimal(str(emissions)),
                period_label=f"FY{year}-DEMO",
                activity_date=date(year, 12, 31),
                location=DEMO_LOCATION,
                source_file="illustrative_demo_data",
                source_sheet="DEMO",
                source_row=year,
                status="demo"
            ))

        db.commit()
        print("Demo data seeded successfully.")

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
