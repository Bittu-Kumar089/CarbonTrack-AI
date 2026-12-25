"""Managing versions of emission factors.

Factors are never edited in place. Publishing a new value means adding a new
version with its own validity window; the version it replaces is closed the
day before. That way every historical record can still point at the exact
number it was calculated with.
"""
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.errors import FactorOverlapError
from backend.models import Activity, EmissionFactor, EmissionRecord
from backend.services import audit

ENTITY = "emission_factor"
FAR_FUTURE = date.max


def _overlaps(a_from: date, a_to: date | None, b_from: date, b_to: date | None) -> bool:
    return a_from <= (b_to or FAR_FUTURE) and b_from <= (a_to or FAR_FUTURE)


def add_factor_version(
    db: Session,
    *,
    activity: Activity,
    co2e_per_unit: float,
    source: str,
    valid_from: date,
    valid_to: date | None = None,
    notes: str | None = None,
    created_by: str = "system",
) -> dict:
    existing = list(
        db.scalars(select(EmissionFactor).where(EmissionFactor.activity_id == activity.id))
    )

    superseded = None
    for factor in existing:
        if not _overlaps(factor.valid_from, factor.valid_to, valid_from, valid_to):
            continue
        # The common case: the current open-ended version gets superseded by a
        # newer one starting later. Close the old one the day before.
        if factor.valid_to is None and factor.valid_from < valid_from:
            superseded = factor
            continue
        raise FactorOverlapError(
            f"Version {factor.version} of '{activity.name}' already covers "
            f"{factor.valid_from.isoformat()} to "
            f"{factor.valid_to.isoformat() if factor.valid_to else 'present'}. "
            "Pick a validity window that doesn't overlap it."
        )

    if superseded is not None:
        closing_date = valid_from - timedelta(days=1)
        audit.record_change(
            db,
            entity_type=ENTITY,
            entity_id=superseded.id,
            action="SUPERSEDED",
            field_name="valid_to",
            old_value=None,
            new_value=closing_date.isoformat(),
            reason=f"Replaced by a new version starting {valid_from.isoformat()}",
            changed_by=created_by,
        )
        superseded.valid_to = closing_date

    next_version = max((f.version for f in existing), default=0) + 1
    unit = existing[0].unit if existing else f"kgCO2e/{activity.unit}"

    factor = EmissionFactor(
        activity=activity,
        version=next_version,
        co2e_per_unit=co2e_per_unit,
        unit=unit,
        source=source,
        valid_from=valid_from,
        valid_to=valid_to,
        notes=notes,
    )
    db.add(factor)
    db.flush()

    audit.record_change(
        db,
        entity_type=ENTITY,
        entity_id=factor.id,
        action="CREATE",
        changed_by=created_by,
        new_value={
            "activity": activity.name,
            "version": factor.version,
            "co2e_per_unit": factor.co2e_per_unit,
            "unit": factor.unit,
            "source": factor.source,
            "valid_from": valid_from.isoformat(),
            "valid_to": valid_to.isoformat() if valid_to else None,
        },
    )

    # Records already sitting inside the new window were calculated with an
    # older version. We don't touch them automatically - just report how many
    # there are so someone can decide whether to recalculate.
    stale_stmt = select(func.count(EmissionRecord.id)).where(
        EmissionRecord.activity_id == activity.id,
        EmissionRecord.activity_date >= valid_from,
        EmissionRecord.factor_id != factor.id,
    )
    if valid_to is not None:
        stale_stmt = stale_stmt.where(EmissionRecord.activity_date <= valid_to)

    return {
        "factor": factor,
        "superseded": superseded,
        "records_to_review": db.scalar(stale_stmt) or 0,
    }
