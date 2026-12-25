"""Master data: activities and their versioned emission factors."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.errors import NotFoundError
from backend.models import Activity, EmissionFactor
from backend.schemas import FactorCreate
from backend.serializers import activity_to_dict, factor_status, factor_to_dict
from backend.services.calculator import resolve_factor
from backend.services.factors import add_factor_version

router = APIRouter(prefix="/api", tags=["Master data"])


def get_activity(db: Session, activity_id: int) -> Activity:
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise NotFoundError(f"Activity {activity_id} does not exist.")
    return activity


@router.get("/activities")
def list_activities(scope: int | None = Query(default=None, ge=1, le=3), db: Session = Depends(get_db)):
    stmt = select(Activity).order_by(Activity.scope, Activity.name)
    if scope:
        stmt = stmt.where(Activity.scope == scope)
    return [activity_to_dict(a) for a in db.scalars(stmt)]


@router.get("/factors")
def list_factors(
    activity_id: int | None = None,
    status: Literal["active", "expired", "upcoming"] | None = None,
    db: Session = Depends(get_db),
):
    stmt = (
        select(EmissionFactor)
        .join(Activity)
        .options(joinedload(EmissionFactor.activity))
        .order_by(Activity.scope, Activity.name, EmissionFactor.version.desc())
    )
    if activity_id:
        stmt = stmt.where(EmissionFactor.activity_id == activity_id)
    factors = db.scalars(stmt).all()
    if status:
        factors = [f for f in factors if factor_status(f) == status]
    return [factor_to_dict(f) for f in factors]


@router.get("/factors/resolve")
def resolve(activity_id: int, on_date: date, db: Session = Depends(get_db)):
    """Which factor would the engine use for this activity on this date?"""
    activity = get_activity(db, activity_id)
    factor = resolve_factor(db, activity, on_date)
    return {"activity": activity_to_dict(activity), "on_date": on_date.isoformat(), "factor": factor_to_dict(factor)}


@router.post("/factors", status_code=201)
def create_factor_version(payload: FactorCreate, db: Session = Depends(get_db)):
    activity = get_activity(db, payload.activity_id)
    result = add_factor_version(
        db,
        activity=activity,
        co2e_per_unit=payload.co2e_per_unit,
        source=payload.source,
        valid_from=payload.valid_from,
        valid_to=payload.valid_to,
        notes=payload.notes,
        created_by=payload.created_by,
    )
    db.commit()

    response = {
        "factor": factor_to_dict(result["factor"]),
        "superseded": factor_to_dict(result["superseded"]) if result["superseded"] else None,
        "records_to_review": result["records_to_review"],
    }
    if result["records_to_review"]:
        response["message"] = (
            f"{result['records_to_review']} existing record(s) fall inside the new window and still use "
            "an older factor. Use POST /api/emissions/recalculate if they should pick up this version."
        )
    return response
