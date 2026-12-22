
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Date,
    DateTime,
    ForeignKey,
    Text,
    JSON,
    Numeric
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


# 1. EMISSION FACTORS
class EmissionFactor(Base):
    __tablename__ = "emission_factors"

    id = Column(Integer, primary_key=True, index=True)

    scope = Column(String(20), nullable=False)
    activity_name = Column(String(255), nullable=False)

    activity_unit = Column(String(50), nullable=False)
    factor_value = Column(Numeric(18, 8), nullable=False)
    factor_unit = Column(String(100), nullable=False)

    source = Column(String(255), nullable=True)

    valid_from = Column(Date, nullable=True)
    valid_to = Column(Date, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

    records = relationship(
        "EmissionRecord",
        back_populates="emission_factor"
    )


# 2. EMISSION RECORDS
class EmissionRecord(Base):
    __tablename__ = "emission_records"

    id = Column(Integer, primary_key=True, index=True)

    scope = Column(String(20), nullable=False)
    activity_name = Column(String(255), nullable=False)

    quantity = Column(Numeric(18, 6), nullable=False)
    activity_unit = Column(String(50), nullable=False)

    emission_factor_id = Column(
        Integer,
        ForeignKey("emission_factors.id"),
        nullable=True
    )

    factor_value_snapshot = Column(Numeric(18, 8), nullable=True)
    factor_unit_snapshot = Column(String(100), nullable=True)

    reported_emissions_tco2 = Column(Numeric(18, 6), nullable=True)
    calculated_emissions_tco2 = Column(Numeric(18, 6), nullable=True)

    # Keep original period information.
    period_label = Column(String(50), nullable=True)
    activity_date = Column(Date, nullable=True)

    location = Column(String(255), nullable=True)

    source_file = Column(String(255), nullable=True)
    source_sheet = Column(String(100), nullable=True)
    source_row = Column(Integer, nullable=True)

    status = Column(String(50), default="imported")

    emission_factor = relationship(
        "EmissionFactor",
        back_populates="records"
    )


# 3. AUDIT LOG
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)

    entity_name = Column(String(100), nullable=False)
    entity_id = Column(Integer, nullable=False)

    action = Column(String(100), nullable=False)

    old_value = Column(JSON, nullable=True)
    new_value = Column(JSON, nullable=True)

    reason = Column(Text, nullable=True)
    actor = Column(String(100), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


# 4. BUSINESS METRICS
class BusinessMetric(Base):
    __tablename__ = "business_metrics"

    id = Column(Integer, primary_key=True, index=True)

    metric_name = Column(String(255), nullable=False)
    metric_value = Column(Numeric(18, 6), nullable=False)
    metric_unit = Column(String(50), nullable=False)

    period_label = Column(String(50), nullable=True)
    metric_date = Column(Date, nullable=True)

    location = Column(String(255), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )
