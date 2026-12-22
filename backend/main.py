
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.database import get_db
from backend.models import EmissionRecord

app = FastAPI(
    title="CarbonTrack AI API",
    description="Carbon Emissions Reporting Platform",
    version="1.0.0",
)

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
                "quantity": record.quantity,
                "activity_unit": record.activity_unit,
                "reported_emissions_tco2": (
                    record.reported_emissions_tco2
                ),
                "period_label": record.period_label,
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
    limit: int = Query(default=10, ge=1, le=50),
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
            detail="Monthly trend is currently supported only for Scope 3 because monthly source periods are available only for Scope 3."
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

from backend.models import BusinessMetric

@app.get("/api/analytics/emission-intensity")
def get_emission_intensity(
    db: Session = Depends(get_db),
):
    metrics = db.query(BusinessMetric).all()

    if not metrics:
        return {
            "status": "data_required",
            "emission_intensity": None,
            "message": (
                "Business production/output data is unavailable. "
                "Emission intensity cannot be calculated."
            ),
            "required_data": [
                "Production quantity",
                "Production unit",
                "Reporting period",
                "Location"
            ]
        }

    return {
        "status": "data_review_required",
        "emission_intensity": None,
        "message": (
            "Business metrics exist, but their units and reporting "
            "periods must be validated and matched with emissions "
            "before calculating intensity."
        )
    }

@app.get("/api/analytics/year-over-year")
def get_year_over_year(
    db: Session = Depends(get_db),
):
    available_periods = (
        db.query(EmissionRecord.scope, EmissionRecord.period_label)
        .filter(EmissionRecord.period_label.isnot(None))
        .distinct()
        .order_by(EmissionRecord.scope, EmissionRecord.period_label)
        .all()
    )

    scope_periods = {}

    for scope, period in available_periods:
        scope_periods.setdefault(scope, []).append(period)

    return {
        "status": "comparison_data_insufficient",
        "year_over_year": None,
        "available_periods": scope_periods,
        "message": (
            "A valid year-over-year comparison requires "
            "comparable emissions data for at least two calendar years. "
            "The current source dataset does not provide this."
        ),
        "data_requirements": [
            "Calendar year for every emissions record",
            "Comparable previous-year emissions data",
            "Consistent emission-factor methodology and units"
        ]
    }
