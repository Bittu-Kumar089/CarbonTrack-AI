"""Reporting queries behind the dashboard.

All figures are in kgCO2e and are based on `EmissionRecord.co2e_kg`, i.e. the
value after any manual override. Every function takes the scopes to include so
the same code serves "Scope 1 + 2" reporting today and Scope 3 later.
"""
import calendar
from collections import defaultdict
from datetime import date

from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from backend.errors import MetricNotFoundError
from backend.models import Activity, BusinessMetric, EmissionRecord

DEFAULT_SCOPES = (1, 2)
SCOPE_LABELS = {1: "Scope 1", 2: "Scope 2", 3: "Scope 3"}

_year = extract("year", EmissionRecord.activity_date)
_month = extract("month", EmissionRecord.activity_date)


def _pct_change(current: float, previous: float) -> float | None:
    if not previous:
        return None
    return round((current - previous) / previous * 100, 2)


def _round(value: float) -> float:
    return round(value or 0.0, 3)


def year_bounds(year: int) -> tuple[date, date]:
    return date(year, 1, 1), date(year, 12, 31)


def available_years(db: Session) -> list[int]:
    years = db.scalars(select(_year).distinct().order_by(_year)).all()
    return [int(y) for y in years if y is not None]


def latest_year(db: Session) -> int:
    years = available_years(db)
    return years[-1] if years else date.today().year


def _months_with_data(db: Session, years: list[int], scopes) -> dict[int, int]:
    stmt = (
        select(_year, func.count(func.distinct(_month)))
        .join(Activity, EmissionRecord.activity_id == Activity.id)
        .where(_year.in_(years), Activity.scope.in_(scopes))
        .group_by(_year)
    )
    found = {int(y): count for y, count in db.execute(stmt)}
    return {y: found.get(y, 0) for y in years}


# --------------------------------------------------------------------------- #
# Year-over-year
# --------------------------------------------------------------------------- #
def year_over_year(db: Session, year: int, scopes=DEFAULT_SCOPES) -> dict:
    previous_year = year - 1
    stmt = (
        select(Activity.scope, _year, func.sum(EmissionRecord.co2e_kg))
        .join(Activity, EmissionRecord.activity_id == Activity.id)
        .where(Activity.scope.in_(scopes), _year.in_([previous_year, year]))
        .group_by(Activity.scope, _year)
    )
    totals = {(scope, int(yr)): total or 0.0 for scope, yr, total in db.execute(stmt)}

    by_scope = []
    for scope in sorted(scopes):
        current = totals.get((scope, year), 0.0)
        previous = totals.get((scope, previous_year), 0.0)
        by_scope.append({
            "scope": scope,
            "label": SCOPE_LABELS[scope],
            "current": _round(current),
            "previous": _round(previous),
            "change": _round(current - previous),
            "change_pct": _pct_change(current, previous),
        })

    current_total = sum(s["current"] for s in by_scope)
    previous_total = sum(s["previous"] for s in by_scope)

    coverage = _months_with_data(db, [previous_year, year], scopes)
    note = None
    if coverage[year] != coverage[previous_year]:
        # Comparing 7 months of this year with 12 months of last year makes
        # the year look great when it isn't. Flag it rather than hide it.
        note = (
            f"{year} has data for {coverage[year]} month(s) and {previous_year} for "
            f"{coverage[previous_year]}, so this is not a like-for-like comparison yet."
        )

    return {
        "current_year": year,
        "previous_year": previous_year,
        "unit": "kgCO2e",
        "scopes": by_scope,
        "total": {
            "current": _round(current_total),
            "previous": _round(previous_total),
            "change": _round(current_total - previous_total),
            "change_pct": _pct_change(current_total, previous_total),
        },
        "months_with_data": {str(y): n for y, n in coverage.items()},
        "note": note,
    }


# --------------------------------------------------------------------------- #
# Monthly trend
# --------------------------------------------------------------------------- #
def monthly_trend(db: Session, year: int, scopes=DEFAULT_SCOPES) -> dict:
    stmt = (
        select(_month, Activity.scope, func.sum(EmissionRecord.co2e_kg))
        .join(Activity, EmissionRecord.activity_id == Activity.id)
        .where(_year == year, Activity.scope.in_(scopes))
        .group_by(_month, Activity.scope)
    )
    sums = {(int(month), scope): total or 0.0 for month, scope, total in db.execute(stmt)}

    months = []
    for month in range(1, 13):
        row = {"month": f"{year}-{month:02d}", "label": calendar.month_abbr[month]}
        total = 0.0
        for scope in sorted(scopes):
            value = sums.get((month, scope), 0.0)
            row[f"scope_{scope}"] = _round(value)
            total += value
        row["total"] = _round(total)
        row["has_data"] = any((month, scope) in sums for scope in scopes)
        months.append(row)

    return {"year": year, "unit": "kgCO2e", "scopes": sorted(scopes), "months": months}


# --------------------------------------------------------------------------- #
# Hotspots - where do the emissions actually come from?
# --------------------------------------------------------------------------- #
def hotspots(db: Session, start: date, end: date, scopes=DEFAULT_SCOPES, limit: int = 8) -> dict:
    total_col = func.sum(EmissionRecord.co2e_kg).label("co2e")
    stmt = (
        select(
            Activity.id, Activity.name, Activity.scope, Activity.category,
            total_col, func.count(EmissionRecord.id),
        )
        .join(Activity, EmissionRecord.activity_id == Activity.id)
        .where(
            EmissionRecord.activity_date >= start,
            EmissionRecord.activity_date <= end,
            Activity.scope.in_(scopes),
        )
        .group_by(Activity.id, Activity.name, Activity.scope, Activity.category)
        .order_by(total_col.desc())
    )
    rows = db.execute(stmt).all()
    grand_total = sum(r.co2e or 0.0 for r in rows)

    sources, cumulative = [], 0.0
    for rank, row in enumerate(rows, start=1):
        share = (row.co2e / grand_total * 100) if grand_total else 0.0
        sources.append({
            "rank": rank,
            "activity_id": row.id,
            "source": row.name,
            "scope": row.scope,
            "category": row.category,
            "co2e_kg": _round(row.co2e),
            "share_pct": round(share, 2),
            "record_count": row[5],
            # Pareto view: the handful of sources that make up the first ~80%
            # of the footprint are the ones worth acting on first.
            "is_major_contributor": cumulative < 80,
        })
        cumulative += share
        sources[-1]["cumulative_pct"] = round(cumulative, 2)

    if len(sources) > limit:
        head, tail = sources[: limit - 1], sources[limit - 1:]
        head.append({
            "rank": None,
            "activity_id": None,
            "source": f"Other sources ({len(tail)})",
            "scope": None,
            "category": "Combined",
            "co2e_kg": _round(sum(s["co2e_kg"] for s in tail)),
            "share_pct": round(sum(s["share_pct"] for s in tail), 2),
            "record_count": sum(s["record_count"] for s in tail),
            "is_major_contributor": False,
            "cumulative_pct": 100.0,
        })
        sources = head

    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "scopes": sorted(scopes),
        "unit": "kgCO2e",
        "total_co2e_kg": _round(grand_total),
        "sources": sources,
    }


# --------------------------------------------------------------------------- #
# Emission intensity
# --------------------------------------------------------------------------- #
def emission_intensity(
    db: Session,
    start: date,
    end: date,
    metric_name: str,
    scopes=DEFAULT_SCOPES,
) -> dict:
    """kgCO2e per unit of a business metric (per tonne of steel, per employee...)."""
    metric_rows = db.execute(
        select(BusinessMetric.metric_date, BusinessMetric.value, BusinessMetric.unit, BusinessMetric.aggregation)
        .where(
            BusinessMetric.metric_name == metric_name,
            BusinessMetric.metric_date >= start,
            BusinessMetric.metric_date <= end,
        )
        .order_by(BusinessMetric.metric_date)
    ).all()
    if not metric_rows:
        raise MetricNotFoundError(
            f"No '{metric_name}' values recorded between {start.isoformat()} and {end.isoformat()}."
        )

    unit = metric_rows[0].unit
    aggregation = metric_rows[0].aggregation
    values = [r.value for r in metric_rows]
    denominator = sum(values) if aggregation == "sum" else sum(values) / len(values)

    emissions_by_month = defaultdict(float)
    stmt = (
        select(_year, _month, func.sum(EmissionRecord.co2e_kg))
        .join(Activity, EmissionRecord.activity_id == Activity.id)
        .where(
            EmissionRecord.activity_date >= start,
            EmissionRecord.activity_date <= end,
            Activity.scope.in_(scopes),
        )
        .group_by(_year, _month)
    )
    for yr, month, total in db.execute(stmt):
        emissions_by_month[(int(yr), int(month))] += total or 0.0
    total_emissions = sum(emissions_by_month.values())

    metric_by_month = defaultdict(list)
    for row in metric_rows:
        metric_by_month[(row.metric_date.year, row.metric_date.month)].append(row.value)

    warnings = []
    missing = sorted(set(emissions_by_month) - set(metric_by_month))
    if missing:
        labels = ", ".join(f"{y}-{m:02d}" for y, m in missing)
        warnings.append(
            f"Emissions exist for months with no '{metric_name}' value ({labels}); "
            "the intensity will be overstated until those are filled in."
        )

    monthly = []
    for key in sorted(set(emissions_by_month) & set(metric_by_month)):
        month_values = metric_by_month[key]
        month_denominator = sum(month_values) if aggregation == "sum" else sum(month_values) / len(month_values)
        if month_denominator > 0:
            monthly.append({
                "month": f"{key[0]}-{key[1]:02d}",
                "co2e_kg": _round(emissions_by_month[key]),
                "metric_value": month_denominator,
                "intensity": round(emissions_by_month[key] / month_denominator, 4),
            })

    intensity = round(total_emissions / denominator, 4) if denominator > 0 else None

    return {
        "metric_name": metric_name,
        "metric_unit": unit,
        "aggregation": aggregation,
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "scopes": sorted(scopes),
        "total_co2e_kg": _round(total_emissions),
        "metric_value": round(denominator, 4),
        "intensity": intensity,
        "intensity_unit": f"kgCO2e/{unit}",
        "intensity_tco2e": round(intensity / 1000, 6) if intensity is not None else None,
        "monthly": monthly,
        "warnings": warnings,
    }


# --------------------------------------------------------------------------- #
# Headline numbers
# --------------------------------------------------------------------------- #
def summary(db: Session, year: int, scopes=DEFAULT_SCOPES) -> dict:
    start, end = year_bounds(year)
    stmt = (
        select(Activity.scope, func.sum(EmissionRecord.co2e_kg), func.count(EmissionRecord.id))
        .join(Activity, EmissionRecord.activity_id == Activity.id)
        .where(
            EmissionRecord.activity_date >= start,
            EmissionRecord.activity_date <= end,
            Activity.scope.in_(scopes),
        )
        .group_by(Activity.scope)
    )
    rows = {scope: (total or 0.0, count) for scope, total, count in db.execute(stmt)}

    overridden = db.scalar(
        select(func.count(EmissionRecord.id))
        .join(Activity, EmissionRecord.activity_id == Activity.id)
        .where(
            EmissionRecord.activity_date >= start,
            EmissionRecord.activity_date <= end,
            Activity.scope.in_(scopes),
            EmissionRecord.override_co2e_kg.is_not(None),
        )
    )

    return {
        "year": year,
        "unit": "kgCO2e",
        "total_co2e_kg": _round(sum(total for total, _ in rows.values())),
        "record_count": sum(count for _, count in rows.values()),
        "overridden_records": overridden or 0,
        "by_scope": [
            {
                "scope": scope,
                "label": SCOPE_LABELS[scope],
                "co2e_kg": _round(rows.get(scope, (0.0, 0))[0]),
                "record_count": rows.get(scope, (0.0, 0))[1],
            }
            for scope in sorted(scopes)
        ],
    }
