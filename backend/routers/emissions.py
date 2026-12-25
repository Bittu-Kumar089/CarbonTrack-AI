"""Emission records: create (Scope 1 / Scope 2), list, override, audit trail."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.errors import NotFoundError, ScopeMismatchError
from backend.models import Activity, AuditLog, EmissionRecord
from backend.routers.master_data import get_activity
from backend.schemas import EmissionCreate, EmissionOverride, OverrideRevert, RecalculateRequest
from backend.serializers import audit_to_dict, record_to_dict
from backend.services import analytics, emissions

router = APIRouter(prefix="/api/emissions", tags=["Emission records"])


def _load_record(db: Session, record_id: int) -> EmissionRecord:
    record = db.scalars(
        select(EmissionRecord)
        .options(joinedload(EmissionRecord.activity), joinedload(EmissionRecord.factor))
        .where(EmissionRecord.id == record_id)
    ).first()
    if record is None:
        raise NotFoundError(f"Emission record {record_id} does not exist.")
    return record


def _create(payload: EmissionCreate, db: Session, required_scope: int | None = None) -> dict:
    activity = get_activity(db, payload.activity_id)
    if required_scope is not None and activity.scope != required_scope:
        raise ScopeMismatchError(
            f"'{activity.name}' is a Scope {activity.scope} activity and can't be "
            f"recorded as Scope {required_scope}."
        )

    record = emissions.create_emission_record(
        db,
        activity=activity,
        activity_date=payload.activity_date,
        quantity=payload.quantity,
        unit=payload.unit,
        facility=payload.facility,
        notes=payload.notes,
        entered_by=payload.entered_by,
    )
    db.commit()
    return record_to_dict(record)


@router.get("")
def list_records(
    scope: int | None = Query(default=None, ge=1, le=3),
    year: int | None = None,
    activity_id: int | None = None,
    overridden: bool | None = None,
    limit: int = Query(default=25, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(EmissionRecord).join(Activity, EmissionRecord.activity_id == Activity.id)
    if scope:
        stmt = stmt.where(Activity.scope == scope)
    if year:
        start, end = analytics.year_bounds(year)
        stmt = stmt.where(EmissionRecord.activity_date.between(start, end))
    if activity_id:
        stmt = stmt.where(EmissionRecord.activity_id == activity_id)
    if overridden is not None:
        column = EmissionRecord.override_co2e_kg
        stmt = stmt.where(column.is_not(None) if overridden else column.is_(None))

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(
        stmt.options(joinedload(EmissionRecord.activity), joinedload(EmissionRecord.factor))
        .order_by(EmissionRecord.activity_date.desc(), EmissionRecord.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return {"total": total, "limit": limit, "offset": offset, "items": [record_to_dict(r) for r in rows]}


@router.post("", status_code=201, summary="Create an emission record (any scope)")
def create_record(payload: EmissionCreate, db: Session = Depends(get_db)):
    return _create(payload, db)


@router.post("/scope-1", status_code=201, summary="Create a Scope 1 (direct) emission record")
def create_scope_1_record(payload: EmissionCreate, db: Session = Depends(get_db)):
    return _create(payload, db, required_scope=1)


@router.post("/scope-2", status_code=201, summary="Create a Scope 2 (purchased energy) emission record")
def create_scope_2_record(payload: EmissionCreate, db: Session = Depends(get_db)):
    return _create(payload, db, required_scope=2)


@router.post("/recalculate", summary="Re-run the engine for an activity after a factor change")
def recalculate(payload: RecalculateRequest, db: Session = Depends(get_db)):
    activity = get_activity(db, payload.activity_id)
    updated = emissions.recalculate_records(
        db,
        activity=activity,
        date_from=payload.date_from,
        date_to=payload.date_to,
        reason=payload.reason,
        changed_by=payload.changed_by,
    )
    db.commit()
    return {"activity": activity.name, "records_updated": updated}


@router.get("/{record_id}")
def get_record(record_id: int, db: Session = Depends(get_db)):
    return record_to_dict(_load_record(db, record_id))


@router.patch("/{record_id}/override", summary="Manually override a record (audited)")
def override_record(record_id: int, payload: EmissionOverride, db: Session = Depends(get_db)):
    record = _load_record(db, record_id)
    emissions.apply_override(
        db,
        record,
        quantity=payload.quantity,
        activity_date=payload.activity_date,
        co2e_kg=payload.co2e_kg,
        reason=payload.reason,
        changed_by=payload.changed_by,
    )
    db.commit()
    return record_to_dict(record)


@router.post("/{record_id}/override/revert", summary="Remove a manual kgCO2e override (audited)")
def revert_record_override(record_id: int, payload: OverrideRevert, db: Session = Depends(get_db)):
    record = _load_record(db, record_id)
    emissions.revert_override(db, record, reason=payload.reason, changed_by=payload.changed_by)
    db.commit()
    return record_to_dict(record)


@router.get("/{record_id}/audit", summary="Full change history of one record")
def record_history(record_id: int, db: Session = Depends(get_db)):
    _load_record(db, record_id)
    entries = db.scalars(
        select(AuditLog)
        .where(AuditLog.entity_type == emissions.ENTITY, AuditLog.entity_id == record_id)
        .order_by(AuditLog.changed_at, AuditLog.id)
    )
    return [audit_to_dict(e) for e in entries]
