
from decimal import Decimal
from sqlalchemy.orm import Session

from backend.models import EmissionRecord
from backend.factor_service import find_valid_factor
from backend.audit_service import create_audit_log


def submit_emission(
    db: Session,
    scope: str,
    activity_name: str,
    quantity: float,
    activity_unit: str,
    activity_date,
    period_label: str | None = None,
    location: str | None = None,
    actor: str = "system",
):
    """
    Submit a new Scope 1 or Scope 2 emission activity.

    If factor validity is unknown, save the activity for review
    without calculating emissions using an unverified factor.
    """

    result = find_valid_factor(
        db=db,
        scope=scope,
        activity_name=activity_name,
        activity_unit=activity_unit,
        activity_date=activity_date,
    )

    factor = result["factor"]

    factor_value_snapshot = None
    factor_unit_snapshot = None
    emission_factor_id = None
    calculated_emissions = None

    if result["status"] == "valid" and factor is not None:
        factor_value_snapshot = factor.factor_value
        factor_unit_snapshot = factor.factor_unit
        emission_factor_id = factor.id

        calculated_emissions = (
            Decimal(str(quantity)) * Decimal(str(factor.factor_value))
        )

        record_status = "submitted"
    else:
        record_status = "pending_review"

    record = EmissionRecord(
        scope=scope,
        activity_name=activity_name,
        quantity=Decimal(str(quantity)),
        activity_unit=activity_unit,
        emission_factor_id=emission_factor_id,
        factor_value_snapshot=factor_value_snapshot,
        factor_unit_snapshot=factor_unit_snapshot,
        calculated_emissions_tco2=calculated_emissions,
        reported_emissions_tco2=None,
        activity_date=activity_date,
        period_label=period_label,
        location=location,
        source_file=None,
        source_sheet=None,
        source_row=None,
        status=record_status,
    )

    try:
        db.add(record)
        db.flush()

        create_audit_log(
            db=db,
            entity_name="EmissionRecord",
            entity_id=record.id,
            action="CREATE",
            new_value={
                "scope": scope,
                "activity_name": activity_name,
                "quantity": float(quantity),
                "activity_unit": activity_unit,
                "activity_date": activity_date.isoformat(),
                "status": record_status,
            },
            reason="Emission activity submitted through API",
            actor=actor,
        )

        db.commit()
        db.refresh(record)

        return {
            "record": record,
            "factor_status": result["status"],
        }

    except Exception:
        db.rollback()
        raise
