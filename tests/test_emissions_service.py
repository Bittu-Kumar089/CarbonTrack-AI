
from types import SimpleNamespace

from backend.emissions_service import calculate_emissions


def make_record(**overrides):
    data = {
        "quantity": 100,
        "factor_value_snapshot": 2.5,
        "reported_emissions_tco2": 250,
        "activity_unit": "tonnes",
        "factor_unit_snapshot": "tCO2/t",
        "scope": "Scope 1",
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def test_calculation_matches_reported_value():
    record = make_record()

    result = calculate_emissions(record)

    assert result["calculated_emissions"] == 250
    assert result["arithmetic_status"] == "PASS"
    assert result["unit_status"] == "CONSISTENT"


def test_calculation_mismatch():
    record = make_record(reported_emissions_tco2=200)

    result = calculate_emissions(record)

    assert result["difference"] == 50
    assert result["arithmetic_status"] == "FAIL"


def test_scope_1_unit_review():
    record = make_record(
        activity_unit="tonnes",
        factor_unit_snapshot="tCO2/KL",
    )

    result = calculate_emissions(record)

    assert result["unit_status"] == "REVIEW_REQUIRED"


def test_scope_2_source_unit_review():
    record = make_record(scope="Scope 2")

    result = calculate_emissions(record)

    assert result["unit_status"] == "REVIEW_SOURCE_UNIT_LABEL"


def test_missing_quantity():
    record = make_record(quantity=None)

    result = calculate_emissions(record)

    assert result["arithmetic_status"] == "NOT_CALCULATED"
    assert result["calculated_emissions"] is None
