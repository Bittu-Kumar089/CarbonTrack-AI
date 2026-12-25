"""Database schema.

    activities ──< emission_factors (versioned, each with a validity window)
        │                 │
        └──< emission_records >──┘   (every record points at the exact factor used)

    audit_log          - who changed what, when and why
    business_metrics   - production volume, headcount... (denominators for intensity)

All emission values are stored in kgCO2e.
"""
from datetime import date, datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Stored as fixed-precision NUMERIC (exact in Postgres) but handed back to
# Python as float, which is plenty for the arithmetic we do.
Amount = Numeric(20, 6, asdecimal=False)


class Activity(Base):
    """Something that causes emissions: a fuel burned, electricity bought, a process."""

    __tablename__ = "activities"
    __table_args__ = (CheckConstraint("scope IN (1, 2, 3)", name="ck_activities_scope"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    scope: Mapped[int] = mapped_column(Integer, index=True)
    category: Mapped[str] = mapped_column(String(80))
    unit: Mapped[str] = mapped_column(String(20))  # unit the activity data is recorded in
    description: Mapped[str | None] = mapped_column(Text)

    factors: Mapped[list["EmissionFactor"]] = relationship(
        back_populates="activity", order_by="EmissionFactor.version"
    )


class EmissionFactor(Base):
    """One version of the CO2e factor for an activity.

    A version applies from `valid_from` to `valid_to` (both inclusive).
    `valid_to` is NULL while the version is still current. Old versions are
    never deleted or edited - they are what keeps historical records reproducible.
    """

    __tablename__ = "emission_factors"
    __table_args__ = (
        UniqueConstraint("activity_id", "version", name="uq_factor_activity_version"),
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="ck_factor_window"),
        CheckConstraint("co2e_per_unit >= 0", name="ck_factor_non_negative"),
        Index("ix_factor_lookup", "activity_id", "valid_from", "valid_to"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"))
    version: Mapped[int] = mapped_column(Integer)
    co2e_per_unit: Mapped[float] = mapped_column(Amount)
    unit: Mapped[str] = mapped_column(String(30))  # e.g. "kgCO2e/L"
    source: Mapped[str] = mapped_column(String(200))
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    activity: Mapped[Activity] = relationship(back_populates="factors")


class EmissionRecord(Base):
    """A single piece of activity data and the emissions calculated from it.

    `calculated_co2e_kg` is always what the engine produced. If somebody
    overrides the result by hand, the manual figure goes into
    `override_co2e_kg` and `co2e_kg` (the value every report uses) follows it.
    Clearing the override falls straight back to the calculated number.
    """

    __tablename__ = "emission_records"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_record_quantity_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), index=True)
    factor_id: Mapped[int] = mapped_column(ForeignKey("emission_factors.id"))
    activity_date: Mapped[date] = mapped_column(Date, index=True)
    quantity: Mapped[float] = mapped_column(Amount)
    # Copy of the factor value at calculation time, so a record can be
    # re-checked by hand without joining anything.
    factor_value: Mapped[float] = mapped_column(Amount)
    calculated_co2e_kg: Mapped[float] = mapped_column(Amount)
    override_co2e_kg: Mapped[float | None] = mapped_column(Amount)
    co2e_kg: Mapped[float] = mapped_column(Amount)
    facility: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="manual")  # manual | seed
    entered_by: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    activity: Mapped[Activity] = relationship()
    factor: Mapped[EmissionFactor] = relationship()

    @property
    def is_overridden(self) -> bool:
        return self.override_co2e_kg is not None


class AuditLog(Base):
    """Append-only trail of manual changes. One row per changed field."""

    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(40))
    field_name: Mapped[str | None] = mapped_column(String(60))
    old_value: Mapped[str | None] = mapped_column(Text)  # JSON-encoded
    new_value: Mapped[str | None] = mapped_column(Text)  # JSON-encoded
    reason: Mapped[str | None] = mapped_column(Text)
    changed_by: Mapped[str] = mapped_column(String(80))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class BusinessMetric(Base):
    """A business figure for a period, e.g. tonnes of steel produced in a month.

    `metric_date` is the last day of the period the value covers.
    `aggregation` says how values combine over a longer window: production
    volumes add up ("sum"), but headcount does not - twelve monthly headcounts
    of 3,000 is still 3,000 employees, so those are averaged ("average").
    """

    __tablename__ = "business_metrics"
    __table_args__ = (
        UniqueConstraint("metric_name", "metric_date", name="uq_metric_name_date"),
        CheckConstraint("aggregation IN ('sum', 'average')", name="ck_metric_aggregation"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    metric_date: Mapped[date] = mapped_column(Date, index=True)
    metric_name: Mapped[str] = mapped_column(String(120), index=True)
    value: Mapped[float] = mapped_column(Amount)
    unit: Mapped[str] = mapped_column(String(30))
    aggregation: Mapped[str] = mapped_column(String(10), default="sum")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
