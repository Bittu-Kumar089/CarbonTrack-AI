
from datetime import date
from sqlalchemy.orm import Session

from backend.models import EmissionFactor


def find_valid_factor(
    db: Session,
    scope: str,
    activity_name: str,
    activity_unit: str,
    activity_date: date,
):
    """
    Find the emission factor applicable on an activity date.

    Only factors with explicitly recorded validity dates
    are considered. Unknown validity is never assumed.
    """

    factors = (
        db.query(EmissionFactor)
        .filter(
            EmissionFactor.scope == scope,
            EmissionFactor.activity_name == activity_name,
            EmissionFactor.activity_unit == activity_unit,
        )
        .all()
    )

    if not factors:
        return {
            "status": "factor_not_found",
            "factor": None,
        }

    valid_factors = [
        factor
        for factor in factors
        if factor.valid_from is not None
        and factor.valid_from <= activity_date
        and (
            factor.valid_to is None
            or activity_date <= factor.valid_to
        )
    ]

    if len(valid_factors) > 1:
        return {
            "status": "overlapping_factor_versions",
            "factor": None,
        }

    if len(valid_factors) == 1:
        factor = valid_factors[0]

        return {
            "status": "valid",
            "factor": factor,
        }

    unknown_factors = [
        factor
        for factor in factors
        if factor.valid_from is None
    ]

    if unknown_factors:
        return {
            "status": "validity_unknown",
            "factor": None,
        }

    return {
        "status": "no_valid_factor_for_date",
        "factor": None,
    }
