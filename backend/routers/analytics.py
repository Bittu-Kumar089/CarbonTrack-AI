"""Analytics endpoints that power the dashboard."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.errors import MetricNotFoundError
from backend.services import analytics

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])

DEFAULT_METRIC = "Tons of Steel Produced"


def parse_scopes(scopes: str) -> tuple[int, ...]:
    try:
        parsed = tuple(sorted({int(s) for s in scopes.split(",") if s.strip()}))
    except ValueError:
        parsed = ()
    if not parsed or any(s not in (1, 2, 3) for s in parsed):
        raise HTTPException(status_code=422, detail="scopes must be a comma-separated list of 1, 2 and/or 3")
    return parsed


def resolve_period(db: Session, year: int | None, start: date | None, end: date | None) -> tuple[date, date]:
    if start or end:
        if not (start and end):
            raise HTTPException(status_code=422, detail="Provide both start and end, or neither.")
        if end < start:
            raise HTTPException(status_code=422, detail="end can't be before start.")
        return start, end
    return analytics.year_bounds(year or analytics.latest_year(db))


ScopesParam = Query(default="1,2", description="Comma-separated scopes, e.g. 1,2")


@router.get("/years", summary="Years that have emission data")
def years(db: Session = Depends(get_db)):
    found = analytics.available_years(db)
    return {"years": found, "latest": found[-1] if found else date.today().year}


@router.get("/summary", summary="Headline totals for a year")
def summary(year: int | None = None, scopes: str = ScopesParam, db: Session = Depends(get_db)):
    return analytics.summary(db, year or analytics.latest_year(db), parse_scopes(scopes))


@router.get("/yoy", summary="Year-over-year emissions by scope")
def year_over_year(year: int | None = None, scopes: str = ScopesParam, db: Session = Depends(get_db)):
    """Total emissions per scope for `year` and the year before (defaults to the latest year with data)."""
    return analytics.year_over_year(db, year or analytics.latest_year(db), parse_scopes(scopes))


@router.get("/monthly-trend", summary="Monthly emissions for a year")
def monthly_trend(year: int | None = None, scopes: str = ScopesParam, db: Session = Depends(get_db)):
    return analytics.monthly_trend(db, year or analytics.latest_year(db), parse_scopes(scopes))


@router.get("/hotspots", summary="Emissions broken down by source")
def hotspots(
    year: int | None = None,
    start: date | None = None,
    end: date | None = None,
    scopes: str = ScopesParam,
    limit: int = Query(default=8, ge=2, le=50),
    db: Session = Depends(get_db),
):
    period_start, period_end = resolve_period(db, year, start, end)
    return analytics.hotspots(db, period_start, period_end, parse_scopes(scopes), limit)


@router.get("/intensity", summary="Emission intensity (kgCO2e per unit of a business metric)")
def intensity(
    metric: str = Query(default=DEFAULT_METRIC, description="Business metric used as the denominator"),
    year: int | None = None,
    start: date | None = None,
    end: date | None = None,
    scopes: str = ScopesParam,
    db: Session = Depends(get_db),
):
    """For a calendar year the response also includes the previous year's
    intensity so the dashboard can show the change."""
    scope_tuple = parse_scopes(scopes)
    period_start, period_end = resolve_period(db, year, start, end)
    result = analytics.emission_intensity(db, period_start, period_end, metric, scope_tuple)

    if not (start or end):
        try:
            prev_start, prev_end = analytics.year_bounds(period_start.year - 1)
            previous = analytics.emission_intensity(db, prev_start, prev_end, metric, scope_tuple)
        except MetricNotFoundError:
            previous = None
        result["previous"] = (
            {"year": period_start.year - 1, "intensity": previous["intensity"], "metric_value": previous["metric_value"]}
            if previous else None
        )
        if previous and previous["intensity"] and result["intensity"] is not None:
            result["change_pct"] = round((result["intensity"] - previous["intensity"]) / previous["intensity"] * 100, 2)
        else:
            result["change_pct"] = None
    return result
