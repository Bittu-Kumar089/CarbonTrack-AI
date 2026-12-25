"""Creating emission records, manual overrides and recalculation.

Anything a person changes on a record goes through this module so it ends up
in the audit log with who did it, why, and what the value used to be.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.errors import NothingToChangeError
from backend.models import Activity, EmissionRecord
from backend.services import audit
from backend.services.calculator import calculate_co2e, resolve_factor
from backend.services.units import convert

ENTITY = "emission_record"


def _snapshot(record: EmissionRecord) -> dict:
    return {
        "activity": record.activity.name,
        "scope": record.activity.scope,
        "activity_date": record.activity_date.isoformat(),
        "quantity": record.quantity,
        "unit": record.activity.unit,
        "factor_id": record.factor_id,
        "factor_value": record.factor_value,
        "co2e_kg": record.co2e_kg,
    }


def _effective_value(record: EmissionRecord) -> float:
    return record.override_co2e_kg if record.override_co2e_kg is not None else record.calculated_co2e_kg


def create_emission_record(
    db: Session,
    *,
    activity: Activity,
    activity_date: date,
    quantity: float,
    unit: str | None = None,
    facility: str | None = None,
    notes: str | None = None,
    entered_by: str = "system",
    source: str = "manual",
    audit_trail: bool = True,
) -> EmissionRecord:
    if unit:
        quantity = convert(quantity, unit, activity.unit)

    factor = resolve_factor(db, activity, activity_date)
    calculated = calculate_co2e(quantity, factor.co2e_per_unit)

    record = EmissionRecord(
        activity=activity,
        factor=factor,
        activity_date=activity_date,
        quantity=quantity,
        factor_value=factor.co2e_per_unit,
        calculated_co2e_kg=calculated,
        co2e_kg=calculated,
        facility=facility,
        notes=notes,
        source=source,
        entered_by=entered_by,
    )
    db.add(record)
    db.flush()  # we need the id for the audit entry

    if audit_trail:
        audit.record_change(
            db,
            entity_type=ENTITY,
            entity_id=record.id,
            action="CREATE",
            changed_by=entered_by,
            new_value=_snapshot(record),
        )
    return record


def apply_override(
    db: Session,
    record: EmissionRecord,
    *,
    reason: str,
    changed_by: str,
    quantity: float | None = None,
    activity_date: date | None = None,
    co2e_kg: float | None = None,
) -> EmissionRecord:
    """Manually correct a record.

    Two kinds of correction are supported:
      * fix the inputs (quantity and/or activity date) - the engine recalculates,
        re-selecting the factor if the date moved into another validity window;
      * replace the result with a manual kgCO2e figure (e.g. a supplier-specific
        value) - the calculated number is kept alongside it for reference.
    Each changed field gets its own audit row sharing the same reason.
    """
    changes: list[tuple[str, object, object]] = []

    if quantity is not None and quantity != record.quantity:
        changes.append(("quantity", record.quantity, quantity))
        record.quantity = quantity

    if activity_date is not None and activity_date != record.activity_date:
        changes.append(("activity_date", record.activity_date.isoformat(), activity_date.isoformat()))
        record.activity_date = activity_date

    if changes:  # inputs moved, so the calculated value has to follow
        factor = resolve_factor(db, record.activity, record.activity_date)
        if factor.id != record.factor_id:
            changes.append(("factor", _factor_label(record.factor), _factor_label(factor)))
            record.factor = factor
            record.factor_value = factor.co2e_per_unit
        recalculated = calculate_co2e(record.quantity, record.factor_value)
        if recalculated != record.calculated_co2e_kg:
            changes.append(("calculated_co2e_kg", record.calculated_co2e_kg, recalculated))
            record.calculated_co2e_kg = recalculated

    if co2e_kg is not None and co2e_kg != record.override_co2e_kg:
        changes.append(("override_co2e_kg", record.override_co2e_kg, co2e_kg))
        record.override_co2e_kg = co2e_kg

    if not changes:
        raise NothingToChangeError("The values submitted are the same as the current ones.")

    previous_total = record.co2e_kg
    record.co2e_kg = _effective_value(record)
    if record.co2e_kg != previous_total:
        changes.append(("co2e_kg", previous_total, record.co2e_kg))

    for field_name, old, new in changes:
        audit.record_change(
            db,
            entity_type=ENTITY,
            entity_id=record.id,
            action="OVERRIDE",
            field_name=field_name,
            old_value=old,
            new_value=new,
            reason=reason,
            changed_by=changed_by,
        )
    return record


def revert_override(db: Session, record: EmissionRecord, *, reason: str, changed_by: str) -> EmissionRecord:
    """Drop a manual kgCO2e figure and go back to the calculated value."""
    if record.override_co2e_kg is None:
        raise NothingToChangeError("This record has no manual override to remove.")

    audit.record_change(
        db,
        entity_type=ENTITY,
        entity_id=record.id,
        action="OVERRIDE_REVERTED",
        field_name="co2e_kg",
        old_value=record.co2e_kg,
        new_value=record.calculated_co2e_kg,
        reason=reason,
        changed_by=changed_by,
    )
    record.override_co2e_kg = None
    record.co2e_kg = record.calculated_co2e_kg
    return record


def recalculate_records(
    db: Session,
    *,
    activity: Activity,
    date_from: date,
    date_to: date | None,
    reason: str,
    changed_by: str,
) -> int:
    """Re-run the engine for an activity's records in a date range.

    Records are never silently recalculated when factors change; this is the
    explicit, audited way to do it (typically after a factor correction).
    Manual overrides are respected - the calculated value is refreshed but the
    figure used in reports stays the manual one.
    """
    stmt = select(EmissionRecord).where(
        EmissionRecord.activity_id == activity.id,
        EmissionRecord.activity_date >= date_from,
    )
    if date_to is not None:
        stmt = stmt.where(EmissionRecord.activity_date <= date_to)

    updated = 0
    for record in db.scalars(stmt):
        factor = resolve_factor(db, activity, record.activity_date)
        recalculated = calculate_co2e(record.quantity, factor.co2e_per_unit)
        if factor.id == record.factor_id and recalculated == record.calculated_co2e_kg:
            continue

        audit.record_change(
            db,
            entity_type=ENTITY,
            entity_id=record.id,
            action="RECALCULATE",
            field_name="calculated_co2e_kg",
            old_value={"factor": _factor_label(record.factor), "co2e_kg": record.calculated_co2e_kg},
            new_value={"factor": _factor_label(factor), "co2e_kg": recalculated},
            reason=reason,
            changed_by=changed_by,
        )
        record.factor = factor
        record.factor_value = factor.co2e_per_unit
        record.calculated_co2e_kg = recalculated
        record.co2e_kg = _effective_value(record)
        updated += 1
    return updated


def _factor_label(factor) -> str:
    return f"v{factor.version}: {factor.co2e_per_unit:g} {factor.unit}"
