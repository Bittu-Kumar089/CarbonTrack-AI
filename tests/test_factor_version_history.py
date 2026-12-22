
from datetime import date

from backend.factor_service import find_valid_factor
from backend.models import Base, EmissionFactor
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


def test_historical_factor_versions():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)
    db = TestingSession()

    try:
        # DEMO ONLY: Synthetic factor version for 2023
        factor_2023 = EmissionFactor(
            scope="Scope 1",
            activity_name="Demo Diesel",
            activity_unit="KL",
            factor_value=2.50,
            factor_unit="tCO2/KL",
            source="[DEMO ONLY] Synthetic factor version 2023",
            valid_from=date(2023, 1, 1),
            valid_to=date(2023, 12, 31),
        )

        # DEMO ONLY: Synthetic factor version for 2024
        factor_2024 = EmissionFactor(
            scope="Scope 1",
            activity_name="Demo Diesel",
            activity_unit="KL",
            factor_value=2.68,
            factor_unit="tCO2/KL",
            source="[DEMO ONLY] Synthetic factor version 2024",
            valid_from=date(2024, 1, 1),
            valid_to=date(2024, 12, 31),
        )

        db.add_all([factor_2023, factor_2024])
        db.commit()

        # Activity in 2023 should select 2023 factor
        result_2023 = find_valid_factor(
            db,
            "Scope 1",
            "Demo Diesel",
            "KL",
            date(2023, 6, 15),
        )

        assert result_2023["status"] == "valid"
        assert float(result_2023["factor"].factor_value) == 2.50

        # Activity in 2024 should select 2024 factor
        result_2024 = find_valid_factor(
            db,
            "Scope 1",
            "Demo Diesel",
            "KL",
            date(2024, 6, 15),
        )

        assert result_2024["status"] == "valid"
        assert float(result_2024["factor"].factor_value) == 2.68

        # Activity in 2025 has no valid factor
        result_2025 = find_valid_factor(
            db,
            "Scope 1",
            "Demo Diesel",
            "KL",
            date(2025, 6, 15),
        )

        assert result_2025["status"] == "no_valid_factor_for_date"

    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
