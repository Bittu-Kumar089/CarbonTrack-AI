"""The emission calculation engine.

    activity data  x  emission factor  =  GHG emissions (kgCO2e)
    e.g. 1,000 L diesel x 2.658 kgCO2e/L = 2,658 kgCO2e

The multiplication is the easy bit. The part that matters is *which* factor is
used: factors are versioned and every version is only valid for a date window,
so the engine looks up the version that was in force on the day the activity
happened - never simply the newest one. A diesel invoice from June 2024 keeps
using the 2024 factor even after the 2026 factors have been loaded.
"""
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.errors import FactorNotFoundError
from backend.models import Activity, EmissionFactor


def find_factor(db: Session, activity_id: int, on_date: date) -> EmissionFactor | None:
    stmt = (
        select(EmissionFactor)
        .where(
            EmissionFactor.activity_id == activity_id,
            EmissionFactor.valid_from <= on_date,
            or_(EmissionFactor.valid_to.is_(None), EmissionFactor.valid_to >= on_date),
        )
        # Windows shouldn't overlap (the factor service enforces that), but if
        # they ever do, the most recently issued version wins.
        .order_by(EmissionFactor.version.desc())
        .limit(1)
    )
    return db.scalars(stmt).first()


def resolve_factor(db: Session, activity: Activity, on_date: date) -> EmissionFactor:
    factor = find_factor(db, activity.id, on_date)
    if factor is None:
        raise FactorNotFoundError(
            f"No emission factor for '{activity.name}' is valid on {on_date.isoformat()}. "
            "Add a factor version that covers this date before recording the activity."
        )
    return factor


def calculate_co2e(quantity: float, factor_value: float) -> float:
    """kgCO2e, rounded to the gram - more precision than that is just noise."""
    return round(quantity * factor_value, 3)
