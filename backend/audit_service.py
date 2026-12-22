
from datetime import datetime, timezone

from backend.models import AuditLog


def create_audit_log(
    db,
    entity_name: str,
    entity_id: int,
    action: str,
    old_value: dict | None = None,
    new_value: dict | None = None,
    reason: str | None = None,
    actor: str = "system",
):
    """
    Create an audit entry for a real database operation.
    The caller is responsible for committing the transaction.
    """

    audit_entry = AuditLog(
        entity_name=entity_name,
        entity_id=entity_id,
        action=action,
        old_value=old_value,
        new_value=new_value,
        reason=reason,
        actor=actor,
        created_at=datetime.now(timezone.utc),
    )

    db.add(audit_entry)

    return audit_entry
