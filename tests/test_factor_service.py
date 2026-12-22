
from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.models import Base, EmissionFactor
from backend.factor_service import find_valid_factor


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(bind=engine)
    session = TestingSession()

    yield session

    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def add_factor(
    db,
    valid_from=None,
    valid_to=None,
    activity_name="Diesel",
    activity_unit="KL",
):
    factor = EmissionFactor(
        scope="Scope 1",
        activity_name=activity_name,
        activity_unit=activity_unit,
        factor_value=2.68,
        factor_unit="tCO2/KL",
        source="[DEMO ONLY] Synthetic test factor",
        valid_from=valid_from,
        valid_to=valid_to,
    )
    db.add(factor)
    db.commit()
    return factor


def test_factor_not_found(db):
    result = find_valid_factor(
        db, "Scope 1", "Diesel", "KL", date(2024, 1, 1)
    )
    assert result["status"] == "factor_not_found"
    assert result["factor"] is None


def test_valid_factor_found(db):
    factor = add_factor(
        db,
        valid_from=date(2024, 1, 1),
        valid_to=date(2024, 12, 31),
    )
    result = find_valid_factor(
        db, "Scope 1", "Diesel", "KL", date(2024, 6, 1)
    )
    assert result["status"] == "valid"
    assert result["factor"].id == factor.id


def test_factor_outside_validity_period(db):
    add_factor(
        db,
        valid_from=date(2024, 1, 1),
        valid_to=date(2024, 12, 31),
    )
    result = find_valid_factor(
        db, "Scope 1", "Diesel", "KL", date(2025, 1, 1)
    )
    assert result["status"] == "no_valid_factor_for_date"


def test_unknown_validity_is_not_assumed(db):
    add_factor(db)
    result = find_valid_factor(
        db, "Scope 1", "Diesel", "KL", date(2024, 6, 1)
    )
    assert result["status"] == "validity_unknown"


def test_overlapping_factor_versions_are_flagged(db):
    add_factor(
        db,
        valid_from=date(2024, 1, 1),
        valid_to=date(2024, 12, 31),
    )
    add_factor(
        db,
        valid_from=date(2024, 6, 1),
        valid_to=date(2025, 5, 31),
    )
    result = find_valid_factor(
        db, "Scope 1", "Diesel", "KL", date(2024, 7, 1)
    )
    assert result["status"] == "overlapping_factor_versions"


def test_different_activity_unit_does_not_match(db):
    add_factor(
        db,
        valid_from=date(2024, 1, 1),
        valid_to=date(2024, 12, 31),
    )
    result = find_valid_factor(
        db, "Scope 1", "Diesel", "tonnes", date(2024, 6, 1)
    )
    assert result["status"] == "factor_not_found"
