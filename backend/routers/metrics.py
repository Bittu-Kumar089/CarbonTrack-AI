from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import BusinessMetric
from backend.schemas import BusinessMetricCreate
from backend.serializers import metric_to_dict
from backend.services import analytics, audit

router = APIRouter(prefix="/api/business-metrics", tags=["Business metrics"])

ENTITY = "business_metric"


@router.get("")
def list_metrics(
    metric_name: str | None = None,
    year: int | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    stmt = select(BusinessMetric).order_by(BusinessMetric.metric_date.desc(), BusinessMetric.metric_name)
    if metric_name:
        stmt = stmt.where(BusinessMetric.metric_name == metric_name)
    if year:
        start, end = analytics.year_bounds(year)
        stmt = stmt.where(BusinessMetric.metric_date.between(start, end))
    return [metric_to_dict(m) for m in db.scalars(stmt.limit(limit))]


@router.get("/names", summary="Distinct metrics available as intensity denominators")
def metric_names(db: Session = Depends(get_db)):
    rows = db.execute(
        select(BusinessMetric.metric_name, BusinessMetric.unit, BusinessMetric.aggregation)
        .distinct()
        .order_by(BusinessMetric.metric_name)
    )
    return [{"metric_name": name, "unit": unit, "aggregation": agg} for name, unit, agg in rows]


@router.post("", status_code=201, summary="Add a business metric (or update the value for that date)")
def upsert_metric(payload: BusinessMetricCreate, db: Session = Depends(get_db)):
    metric = db.scalars(
        select(BusinessMetric).where(
            BusinessMetric.metric_name == payload.metric_name,
            BusinessMetric.metric_date == payload.metric_date,
        )
    ).first()

    if metric is None:
        metric = BusinessMetric(
            metric_date=payload.metric_date,
            metric_name=payload.metric_name,
            value=payload.value,
            unit=payload.unit,
            aggregation=payload.aggregation,
        )
        db.add(metric)
        db.flush()
        audit.record_change(
            db, entity_type=ENTITY, entity_id=metric.id, action="CREATE",
            changed_by=payload.entered_by, new_value=metric_to_dict(metric),
        )
        created = True
    else:
        # Re-submitting a period corrects it; keep the old figure in the audit log.
        audit.record_change(
            db, entity_type=ENTITY, entity_id=metric.id, action="UPDATE", field_name="value",
            old_value=metric.value, new_value=payload.value, changed_by=payload.entered_by,
            reason="Value re-submitted for an existing period",
        )
        metric.value = payload.value
        metric.unit = payload.unit
        metric.aggregation = payload.aggregation
        created = False

    db.commit()
    return {"created": created, "metric": metric_to_dict(metric)}
