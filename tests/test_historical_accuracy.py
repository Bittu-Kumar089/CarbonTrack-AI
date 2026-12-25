"""Tests for historical factor resolution, versioning, and unit conversion."""


def _activity_id(client, code: str) -> int:
    activities = client.get("/api/activities").json()
    return next(a["id"] for a in activities if a["code"] == code)


def test_diesel_uses_factor_valid_on_activity_date(client):
    diesel_id = _activity_id(client, "diesel")

    # 2022 DEFRA diesel factor is 2.7055 kgCO2e/L (v1)
    r_2022 = client.post(
        "/api/emissions/scope-1",
        json={
            "activity_id": diesel_id,
            "activity_date": "2022-06-15",
            "quantity": 1000,
            "entered_by": "qa.tester",
        },
    )
    assert r_2022.status_code == 201
    body_2022 = r_2022.json()
    assert body_2022["factor"]["version"] == 1
    assert body_2022["factor"]["co2e_per_unit"] == 2.7055
    assert body_2022["calculated_co2e_kg"] == 2705.5

    # 2026 DEFRA diesel factor is 2.6580 kgCO2e/L (v5)
    r_2026 = client.post(
        "/api/emissions/scope-1",
        json={
            "activity_id": diesel_id,
            "activity_date": "2026-06-15",
            "quantity": 1000,
            "entered_by": "qa.tester",
        },
    )
    assert r_2026.status_code == 201
    body_2026 = r_2026.json()
    assert body_2026["factor"]["version"] == 5
    assert body_2026["factor"]["co2e_per_unit"] == 2.658
    assert body_2026["calculated_co2e_kg"] == 2658.0


def test_grid_electricity_respects_financial_year_boundary(client):
    grid_id = _activity_id(client, "grid_electricity")

    # March 31, 2025 is the last day of FY2024-25 (0.727 kgCO2e/kWh, v3)
    res_mar = client.get(f"/api/factors/resolve?activity_id={grid_id}&on_date=2025-03-31")
    assert res_mar.status_code == 200
    assert res_mar.json()["factor"]["version"] == 3
    assert res_mar.json()["factor"]["co2e_per_unit"] == 0.727

    # April 1, 2025 starts FY2025-26 (0.710 kgCO2e/kWh, v4)
    res_apr = client.get(f"/api/factors/resolve?activity_id={grid_id}&on_date=2025-04-01")
    assert res_apr.status_code == 200
    assert res_apr.json()["factor"]["version"] == 4
    assert res_apr.json()["factor"]["co2e_per_unit"] == 0.71


def test_date_before_any_factor_is_rejected(client):
    diesel_id = _activity_id(client, "diesel")
    res = client.post(
        "/api/emissions/scope-1",
        json={
            "activity_id": diesel_id,
            "activity_date": "2019-05-01",
            "quantity": 100,
            "entered_by": "qa.tester",
        },
    )
    assert res.status_code == 422


def test_unit_conversion_and_mismatch(client):
    diesel_id = _activity_id(client, "diesel")

    # 2 kL should convert to 2000 L before applying the 2026 factor (2.658)
    ok = client.post(
        "/api/emissions/scope-1",
        json={
            "activity_id": diesel_id,
            "activity_date": "2026-02-10",
            "quantity": 2,
            "unit": "kL",
            "entered_by": "qa.tester",
        },
    )
    assert ok.status_code == 201
    assert ok.json()["quantity"] == 2000.0
    assert ok.json()["calculated_co2e_kg"] == 5316.0

    # Submitting kWh for diesel must be rejected
    bad = client.post(
        "/api/emissions/scope-1",
        json={
            "activity_id": diesel_id,
            "activity_date": "2026-02-10",
            "quantity": 500,
            "unit": "kWh",
            "entered_by": "qa.tester",
        },
    )
    assert bad.status_code == 422


def test_publishing_new_factor_supersedes_open_version_and_blocks_overlap(client):
    diesel_id = _activity_id(client, "diesel")

    # Publish v6 starting 2026-07-01; v5 (open-ended from 2026-01-01) should close on 2026-06-30
    created = client.post(
        "/api/factors",
        json={
            "activity_id": diesel_id,
            "co2e_per_unit": 2.64,
            "source": "DEFRA Mid-Year Revision 2026",
            "valid_from": "2026-07-01",
            "created_by": "sustainability.lead",
        },
    )
    assert created.status_code == 201
    data = created.json()
    assert data["factor"]["version"] == 6
    assert data["superseded"]["version"] == 5
    assert data["superseded"]["valid_to"] == "2026-06-30"

    # Attempting to overlap an expired 2024 window must fail with 409 Conflict
    overlap = client.post(
        "/api/factors",
        json={
            "activity_id": diesel_id,
            "co2e_per_unit": 2.70,
            "source": "Duplicate 2024 Factor",
            "valid_from": "2024-06-01",
            "valid_to": "2024-12-31",
            "created_by": "sustainability.lead",
        },
    )
    assert overlap.status_code == 409
