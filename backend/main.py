from datetime import date

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel, Field

from backend.models import EmissionFactor, BusinessMetric, AuditLog, EmissionRecord
from backend.audit_service import create_audit_log
from backend.database import get_db
from backend.factor_service import find_valid_factor
from backend.emission_submission_service import submit_emission


app = FastAPI(
    title="CarbonTrack AI API",
    description="Carbon Emissions Reporting Platform",
    version="1.0.0",
)


class FactorValidityUpdate(BaseModel):
    valid_from: date
    valid_to: date | None = None
    actor: str = "system"


class BusinessMetricCreate(BaseModel):
    metric_name: str
    metric_value: float
    metric_unit: str
    period_label: str
    metric_date: date | None = None
    location: str | None = None
    actor: str = "system"


class EmissionSubmissionCreate(BaseModel):
    activity_name: str = Field(..., min_length=1)
    quantity: float = Field(..., gt=0)
    activity_unit: str = Field(..., min_length=1)
    activity_date: date
    period_label: str | None = None
    location: str | None = None
    actor: str = "system"


# Allow frontend development server to access the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "CarbonTrack AI API",
    }


@app.get("/api/emissions")
def get_emissions(
    scope: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(EmissionRecord)

    if scope:
        query = query.filter(EmissionRecord.scope == scope)

    total = query.count()

    records = (
        query.order_by(EmissionRecord.id)
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "records": [
            {
                "id": record.id,
                "scope": record.scope,
                "activity_name": record.activity_name,
                "quantity": (
                    float(record.quantity)
                    if record.quantity is not None else None
                ),
                "activity_unit": record.activity_unit,
                "reported_emissions_tco2": (
                    float(record.reported_emissions_tco2)
                    if record.reported_emissions_tco2 is not None else None
                ),
                "calculated_emissions_tco2": (
                    float(record.calculated_emissions_tco2)
                    if record.calculated_emissions_tco2 is not None else None
                ),
                "period_label": record.period_label,
                "activity_date": (
                    record.activity_date.isoformat()
                    if record.activity_date else None
                ),
                "location": record.location,
                "status": record.status,
            }
            for record in records
        ],
    }


@app.get("/api/summary")
def get_summary(db: Session = Depends(get_db)):
    total_records = db.query(EmissionRecord).count()

    scope_results = (
        db.query(
            EmissionRecord.scope,
            func.count(EmissionRecord.id),
            func.sum(EmissionRecord.reported_emissions_tco2),
        )
        .group_by(EmissionRecord.scope)
        .all()
    )

    scope_summary = []

    for scope, count, reported_total in scope_results:
        scope_summary.append({
            "scope": scope,
            "records": count,
            "reported_emissions_tco2": float(reported_total or 0),
        })

    return {
        "total_records": total_records,
        "scope_summary": scope_summary,
        "note": (
            "Totals use source-reported emissions. "
            "Unit and emission-factor validity still require review."
        ),
    }


@app.get("/api/analytics/hotspots")
def get_emission_hotspots(
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results = (
        db.query(
            EmissionRecord.scope,
            EmissionRecord.activity_name,
            func.count(EmissionRecord.id).label("record_count"),
            func.sum(
                EmissionRecord.reported_emissions_tco2
            ).label("total_emissions"),
        )
        .group_by(
            EmissionRecord.scope,
            EmissionRecord.activity_name,
        )
        .order_by(
            func.sum(
                EmissionRecord.reported_emissions_tco2
            ).desc()
        )
        .limit(limit)
        .all()
    )

    hotspots = []

    for scope, activity, count, emissions in results:
        hotspots.append({
            "scope": scope,
            "activity_name": activity,
            "record_count": count,
            "reported_emissions_tco2": float(emissions or 0),
        })

    return {
        "total_hotspots_returned": len(hotspots),
        "hotspots": hotspots,
        "note": (
            "Rankings use source-reported emissions. "
            "Emission-factor units and methodology require validation."
        ),
    }


@app.get("/api/analytics/monthly-trend")
def get_monthly_emissions_trend(
    scope: str = "Scope 3",
    db: Session = Depends(get_db),
):
    if scope != "Scope 3":
        raise HTTPException(
            status_code=400,
            detail=(
                "Monthly trend is currently supported only for Scope 3 "
                "because monthly source periods are available only for Scope 3."
            ),
        )

    results = (
        db.query(
            EmissionRecord.period_label,
            func.sum(
                EmissionRecord.reported_emissions_tco2
            ).label("total_emissions"),
            func.count(EmissionRecord.id).label("record_count"),
        )
        .filter(
            EmissionRecord.scope == scope,
            EmissionRecord.period_label.isnot(None),
        )
        .group_by(EmissionRecord.period_label)
        .order_by(EmissionRecord.period_label)
        .all()
    )

    monthly_data = []

    for period, emissions, count in results:
        monthly_data.append({
            "month": period,
            "reported_emissions_tco2": float(emissions or 0),
            "record_count": count,
        })

    return {
        "scope": scope,
        "months_returned": len(monthly_data),
        "monthly_data": monthly_data,
        "note": (
            "Monthly values use source-reported Scope 3 emissions. "
            "Factor units and methodology require validation."
        ),
    }




@app.get("/api/analytics/emission-intensity")
def get_emission_intensity(
    db: Session = Depends(get_db),
):
    metric = db.query(BusinessMetric).filter(
        BusinessMetric.metric_name == "Tons of Steel Produced",
        BusinessMetric.period_label == "FY2024-DEMO",
        BusinessMetric.location == "DEMO ONLY - Illustrative Data",
    ).first()

    if not metric or metric.metric_value <= 0:
        return {
            "status": "data_required",
            "emission_intensity": None,
            "message": "Matching production data is unavailable.",
        }

    emissions = db.query(
        func.sum(EmissionRecord.reported_emissions_tco2)
    ).filter(
        EmissionRecord.scope.in_(["Scope 1", "Scope 2"]),
        EmissionRecord.period_label == "FY2024-DEMO",
        EmissionRecord.location == "DEMO ONLY - Illustrative Data",
    ).scalar()

    if emissions is None:
        return {
            "status": "data_required",
            "emission_intensity": None,
            "message": "Matching emissions data is unavailable.",
        }

    intensity = float(emissions) / float(metric.metric_value)

    return {
        "status": "success",
        "emission_intensity": round(intensity, 6),
        "total_emissions_tco2": float(emissions),
        "production_quantity": float(metric.metric_value),
        "production_unit": metric.metric_unit,
        "period": "FY2024",
        "is_demo": True,
        "message": "Illustrative demo calculation. Not actual company emissions.",
    }


@app.get("/api/analytics/year-over-year")
def get_year_over_year(
    db: Session = Depends(get_db),
):
    demo_location = "DEMO ONLY - Illustrative Data"

    results = (
        db.query(
            EmissionRecord.scope,
            EmissionRecord.period_label,
            func.sum(EmissionRecord.reported_emissions_tco2),
        )
        .filter(
            EmissionRecord.location == demo_location,
            EmissionRecord.scope.in_(["Scope 1", "Scope 2"]),
            EmissionRecord.period_label.in_([
                "FY2023-DEMO",
                "FY2024-DEMO",
            ]),
        )
        .group_by(
            EmissionRecord.scope,
            EmissionRecord.period_label,
        )
        .all()
    )

    totals = {
        "Scope 1": {"FY2023": 0.0, "FY2024": 0.0},
        "Scope 2": {"FY2023": 0.0, "FY2024": 0.0},
    }

    for scope, period, emissions in results:
        year = period.replace("-DEMO", "")
        if scope in totals and year in totals[scope]:
            totals[scope][year] = float(emissions or 0)

    comparison = {}
    for scope, values in totals.items():
        previous = values["FY2023"]
        current = values["FY2024"]
        change_percent = (
            ((current - previous) / previous) * 100
            if previous != 0 else None
        )
        comparison[scope] = {
            "FY2023": previous,
            "FY2024": current,
            "change_percent": (
                round(change_percent, 2)
                if change_percent is not None else None
            ),
        }

    return {
        "status": "success",
        "is_demo": True,
        "years": ["FY2023", "FY2024"],
        "year_over_year": comparison,
        "comparison_data": [
            {
                "year": year,
                "scope_1": totals["Scope 1"][year],
                "scope_2": totals["Scope 2"][year],
            }
            for year in ["FY2023", "FY2024"]
        ],
        "message": (
            "Illustrative demo data only; "
            "not actual company emissions."
        ),
    }


@app.put("/api/emission-factors/{factor_id}/validity")
def update_factor_validity(
    factor_id: int,
    payload: FactorValidityUpdate,
    db: Session = Depends(get_db),
):
    factor = db.query(EmissionFactor).filter(
        EmissionFactor.id == factor_id
    ).first()

    if not factor:
        raise HTTPException(
            status_code=404,
            detail="Emission factor not found",
        )

    if payload.valid_to and payload.valid_to < payload.valid_from:
        raise HTTPException(
            status_code=400,
            detail="valid_to cannot be earlier than valid_from",
        )

    old_value = {
        "valid_from": (
            factor.valid_from.isoformat()
            if factor.valid_from else None
        ),
        "valid_to": (
            factor.valid_to.isoformat()
            if factor.valid_to else None
        ),
    }

    factor.valid_from = payload.valid_from
    factor.valid_to = payload.valid_to

    new_value = {
        "valid_from": payload.valid_from.isoformat(),
        "valid_to": (
            payload.valid_to.isoformat()
            if payload.valid_to else None
        ),
    }

    create_audit_log(
        db=db,
        entity_name="EmissionFactor",
        entity_id=factor.id,
        action="UPDATE_VALIDITY",
        old_value=old_value,
        new_value=new_value,
        reason="Emission factor validity updated",
        actor=payload.actor,
    )

    try:
        db.commit()
        return {
            "message": "Factor validity updated and audit logged",
            "factor_id": factor.id,
            "valid_from": new_value["valid_from"],
            "valid_to": new_value["valid_to"],
        }
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update factor validity",
        )


@app.post("/api/business-metrics")
def create_business_metric(
    payload: BusinessMetricCreate,
    db: Session = Depends(get_db),
):
    if payload.metric_value < 0:
        raise HTTPException(
            status_code=400,
            detail="Metric value cannot be negative",
        )

    metric = BusinessMetric(
        metric_name=payload.metric_name,
        metric_value=payload.metric_value,
        metric_unit=payload.metric_unit,
        period_label=payload.period_label,
        metric_date=payload.metric_date,
        location=payload.location,
    )

    db.add(metric)
    db.flush()

    create_audit_log(
        db=db,
        entity_name="BusinessMetric",
        entity_id=metric.id,
        action="CREATE",
        new_value={
            "metric_name": metric.metric_name,
            "metric_value": float(metric.metric_value),
            "metric_unit": metric.metric_unit,
            "period_label": metric.period_label,
            "location": metric.location,
        },
        reason="Business metric created through API",
        actor=payload.actor,
    )

    try:
        db.commit()
        db.refresh(metric)

        return {
            "message": "Business metric created and audit logged",
            "metric_id": metric.id,
            "metric_name": metric.metric_name,
        }
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create business metric",
        )


@app.get("/api/audit-logs")
def get_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .order_by(AuditLog.id.desc())
        .limit(limit)
        .all()
    )

    return {
        "total_returned": len(logs),
        "audit_logs": [
            {
                "id": log.id,
                "entity_name": log.entity_name,
                "entity_id": log.entity_id,
                "action": log.action,
                "old_value": log.old_value,
                "new_value": log.new_value,
                "reason": log.reason,
                "actor": log.actor,
                "created_at": (
                    log.created_at.isoformat()
                    if log.created_at else None
                ),
            }
            for log in logs
        ],
    }


@app.get("/api/analytics/factor-validity-status")
def factor_validity_status(db: Session = Depends(get_db)):
    factors = db.query(EmissionFactor).all()

    total_factors = len(factors)
    known_validity = sum(
        1 for factor in factors
        if factor.valid_from is not None
    )
    unknown_validity = total_factors - known_validity

    return {
        "total_factors": total_factors,
        "validity_known": known_validity,
        "validity_unknown": unknown_validity,
        "status": (
            "review_required"
            if unknown_validity > 0
            else "validity_dates_available"
        ),
        "message": (
            "Some emission factors are missing effective-from dates. "
            "Historical accuracy cannot be confirmed for those factors."
            if unknown_validity > 0
            else "Effective-from dates are available for all factors."
        ),
    }


@app.get("/api/emission-factors/lookup")
def lookup_emission_factor(
    scope: str = Query(..., description="Example: Scope 1"),
    activity_name: str = Query(..., description="Example: Diesel"),
    activity_unit: str = Query(..., description="Example: KL"),
    activity_date: date = Query(
        ...,
        description="Activity date in YYYY-MM-DD format",
    ),
    db: Session = Depends(get_db),
):
    result = find_valid_factor(
        db=db,
        scope=scope,
        activity_name=activity_name,
        activity_unit=activity_unit,
        activity_date=activity_date,
    )

    factor = result["factor"]

    response = {
        "status": result["status"],
        "activity": activity_name,
        "scope": scope,
        "activity_unit": activity_unit,
        "activity_date": activity_date.isoformat(),
        "factor": None,
    }

    if factor is not None:
        response["factor"] = {
            "factor_id": factor.id,
            "factor_value": float(factor.factor_value),
            "factor_unit": factor.factor_unit,
            "source": factor.source,
            "valid_from": (
                factor.valid_from.isoformat()
                if factor.valid_from else None
            ),
            "valid_to": (
                factor.valid_to.isoformat()
                if factor.valid_to else None
            ),
        }

    return response


def create_emission_submission(
    scope: str,
    payload: EmissionSubmissionCreate,
    db: Session,
):
    activity_name = payload.activity_name.strip()
    activity_unit = payload.activity_unit.strip()

    if not activity_name:
        raise HTTPException(
            status_code=422,
            detail="activity_name cannot be blank",
        )

    if not activity_unit:
        raise HTTPException(
            status_code=422,
            detail="activity_unit cannot be blank",
        )

    try:
        result = submit_emission(
            db=db,
            scope=scope,
            activity_name=activity_name,
            quantity=payload.quantity,
            activity_unit=activity_unit,
            activity_date=payload.activity_date,
            period_label=payload.period_label,
            location=payload.location,
            actor=payload.actor,
        )
    except Exception as exc:
        # The service rolls back the transaction before propagating errors.
        raise HTTPException(
            status_code=500,
            detail="Could not save emission submission",
        ) from exc

    record = result["record"]

    return {
        "message": "Emission activity submitted successfully",
        "record_id": record.id,
        "scope": record.scope,
        "activity_name": record.activity_name,
        "factor_status": result["factor_status"],
        "record_status": record.status,
        "calculated_emissions_tco2": (
            float(record.calculated_emissions_tco2)
            if record.calculated_emissions_tco2 is not None
            else None
        ),
    }


@app.post("/api/emissions/scope-1", status_code=201)
def submit_scope_1(
    payload: EmissionSubmissionCreate,
    db: Session = Depends(get_db),
):
    return create_emission_submission(
        scope="Scope 1",
        payload=payload,
        db=db,
    )


@app.post("/api/emissions/scope-2", status_code=201)
def submit_scope_2(
    payload: EmissionSubmissionCreate,
    db: Session = Depends(get_db),
):
    return create_emission_submission(
        scope="Scope 2",
        payload=payload,
        db=db,
    )
