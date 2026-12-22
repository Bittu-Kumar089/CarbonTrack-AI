
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app, get_db
from backend.models import Base, EmissionFactor, EmissionRecord, AuditLog


@pytest.fixture
def test_client():
    # Create a separate in-memory SQLite database.
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.mark.parametrize(
    "endpoint, scope",
    [
        ("/api/emissions/scope-1", "Scope 1"),
        ("/api/emissions/scope-2", "Scope 2"),
    ],
)
def test_scope_submission_with_valid_factor(
    test_client, endpoint, scope
):
    client, SessionLocal = test_client

    # Add a synthetic factor valid for the submission date.
    db = SessionLocal()

    factor = EmissionFactor(
        scope=scope,
        activity_name="Demo Diesel",
        activity_unit="litre",
        factor_value=2.5,
        factor_unit="kg CO2e/litre",
        source="Synthetic test data",
        valid_from=date(2024, 1, 1),
        valid_to=None,
    )

    db.add(factor)
    db.commit()
    db.close()

    response = client.post(
        endpoint,
        json={
            "activity_name": "Demo Diesel",
            "quantity": 100,
            "activity_unit": "litre",
            "activity_date": "2024-06-15",
            "period_label": "June 2024",
            "location": "Test Location",
            "actor": "pytest",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["scope"] == scope
    assert data["factor_status"] == "valid"
    assert data["record_status"] == "submitted"
    assert data["calculated_emissions_tco2"] == 250.0

    db = SessionLocal()

    record = db.query(EmissionRecord).filter_by(
        id=data["record_id"]
    ).first()

    audit = db.query(AuditLog).filter_by(
        entity_name="EmissionRecord",
        entity_id=data["record_id"],
        action="CREATE",
    ).first()

    assert record is not None
    assert audit is not None

    db.close()


def test_submission_without_valid_factor_goes_to_review(
    test_client,
):
    client, SessionLocal = test_client

    response = client.post(
        "/api/emissions/scope-1",
        json={
            "activity_name": "Unknown Demo Activity",
            "quantity": 50,
            "activity_unit": "litre",
            "activity_date": "2024-06-15",
            "period_label": "June 2024",
            "location": "Test Location",
            "actor": "pytest",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["factor_status"] == "factor_not_found"
    assert data["record_status"] == "pending_review"
    assert data["calculated_emissions_tco2"] is None

    db = SessionLocal()

    record = db.query(EmissionRecord).filter_by(
        id=data["record_id"]
    ).first()

    audit = db.query(AuditLog).filter_by(
        entity_name="EmissionRecord",
        entity_id=data["record_id"],
        action="CREATE",
    ).first()

    assert record is not None
    assert record.status == "pending_review"
    assert record.emission_factor_id is None
    assert audit is not None

    db.close()
