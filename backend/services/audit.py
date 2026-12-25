import json
from typing import Any

from sqlalchemy.orm import Session

from backend.models import AuditLog


def _encode(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, default=str)


def decode(value: str | None) -> Any:
    if value is None:
        return None
    try:
        return json.loads(value)
    except ValueError:
        return value


def record_change(
    db: Session,
    *,
    entity_type: str,
    entity_id: int,
    action: str,
    changed_by: str,
    field_name: str | None = None,
    old_value: Any = None,
    new_value: Any = None,
    reason: str | None = None,
) -> AuditLog:
    """Add an audit entry to the current transaction.

    The entry is committed together with the change it describes, so we can
    never end up with a change that has no audit row (or the other way round).
    """
    entry = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        field_name=field_name,
        old_value=_encode(old_value),
        new_value=_encode(new_value),
        reason=reason,
        changed_by=changed_by,
    )
    db.add(entry)
    return entry
