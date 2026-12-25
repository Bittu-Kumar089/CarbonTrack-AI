from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import AuditLog
from backend.serializers import audit_to_dict

router = APIRouter(prefix="/api/audit-log", tags=["Audit log"])


@router.get("")
def list_audit_entries(
    entity_type: str | None = None,
    entity_id: int | None = None,
    action: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if action:
        stmt = stmt.where(AuditLog.action == action.upper())

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    entries = db.scalars(stmt.order_by(AuditLog.changed_at.desc(), AuditLog.id.desc()).limit(limit).offset(offset))
    return {"total": total, "items": [audit_to_dict(e) for e in entries]}
