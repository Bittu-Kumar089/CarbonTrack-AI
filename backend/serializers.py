"""Turning ORM objects into JSON-friendly dicts."""
from datetime import date

from backend.models import Activity, AuditLog, BusinessMetric, EmissionFactor, EmissionRecord
from backend.services.audit import decode


def _iso(value):
    return value.isoformat() if value is not None else None


def factor_status(factor: EmissionFactor, today: date | None = None) -> str:
    today = today or date.today()
    if factor.valid_from > today:
        return "upcoming"
    if factor.valid_to is not None and factor.valid_to < today:
        return "expired"
    return "active"


def activity_to_dict(activity: Activity) -> dict:
    return {
        "id": activity.id,
        "code": activity.code,
        "name": activity.name,
        "scope": activity.scope,
        "category": activity.category,
        "unit": activity.unit,
        "description": activity.description,
    }


def factor_to_dict(factor: EmissionFactor) -> dict:
    return {
        "id": factor.id,
        "activity_id": factor.activity_id,
        "activity_name": factor.activity.name,
        "scope": factor.activity.scope,
        "version": factor.version,
        "co2e_per_unit": factor.co2e_per_unit,
        "unit": factor.unit,
        "source": factor.source,
        "valid_from": _iso(factor.valid_from),
        "valid_to": _iso(factor.valid_to),
        "status": factor_status(factor),
        "notes": factor.notes,
    }


def record_to_dict(record: EmissionRecord) -> dict:
    factor = record.factor
    return {
        "id": record.id,
        "activity_id": record.activity_id,
        "activity_name": record.activity.name,
        "scope": record.activity.scope,
        "category": record.activity.category,
        "activity_date": _iso(record.activity_date),
        "quantity": record.quantity,
        "unit": record.activity.unit,
        "factor": {
            "id": factor.id,
            "version": factor.version,
            "co2e_per_unit": record.factor_value,
            "unit": factor.unit,
            "source": factor.source,
            "valid_from": _iso(factor.valid_from),
            "valid_to": _iso(factor.valid_to),
        },
        "calculated_co2e_kg": record.calculated_co2e_kg,
        "override_co2e_kg": record.override_co2e_kg,
        "co2e_kg": record.co2e_kg,
        "is_overridden": record.is_overridden,
        "facility": record.facility,
        "notes": record.notes,
        "source": record.source,
        "entered_by": record.entered_by,
        "created_at": _iso(record.created_at),
        "updated_at": _iso(record.updated_at),
    }


def audit_to_dict(entry: AuditLog) -> dict:
    return {
        "id": entry.id,
        "entity_type": entry.entity_type,
        "entity_id": entry.entity_id,
        "action": entry.action,
        "field_name": entry.field_name,
        "old_value": decode(entry.old_value),
        "new_value": decode(entry.new_value),
        "reason": entry.reason,
        "changed_by": entry.changed_by,
        "changed_at": _iso(entry.changed_at),
    }


def metric_to_dict(metric: BusinessMetric) -> dict:
    return {
        "id": metric.id,
        "metric_date": _iso(metric.metric_date),
        "metric_name": metric.metric_name,
        "value": metric.value,
        "unit": metric.unit,
        "aggregation": metric.aggregation,
    }
