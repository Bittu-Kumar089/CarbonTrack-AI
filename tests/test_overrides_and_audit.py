"""Tests for Scope 1/2 creation, manual overrides, reversion, and audit trail."""


def _activity_id(client, code: str) -> int:
    activities = client.get("/api/activities").json()
    return next(a["id"] for a in activities if a["code"] == code)


def test_scope_endpoint_enforces_scope_match(client):
    grid_id = _activity_id(client, "grid_electricity")

    wrong = client.post(
        "/api/emissions/scope-1",
        json={
            "activity_id": grid_id,
            "activity_date": "2026-05-01",
            "quantity": 1000,
            "entered_by": "qa.tester",
        },
    )
    assert wrong.status_code == 422

    right = client.post(
        "/api/emissions/scope-2",
        json={
            "activity_id": grid_id,
            "activity_date": "2026-05-01",
            "quantity": 1000,
            "entered_by": "qa.tester",
        },
    )
    assert right.status_code == 201
    assert right.json()["scope"] == 2
    assert right.json()["co2e_kg"] == 698.0


def test_manual_override_and_revert_produce_complete_audit_trail(client):
    diesel_id = _activity_id(client, "diesel")

    created = client.post(
        "/api/emissions/scope-1",
        json={
            "activity_id": diesel_id,
            "activity_date": "2026-03-10",
            "quantity": 500,
            "entered_by": "analyst.one",
        },
    ).json()
    record_id = created["id"]
    assert created["calculated_co2e_kg"] == 1329.0
    assert created["is_overridden"] is False

    # Apply a manual kgCO2e override
    overridden = client.patch(
        f"/api/emissions/{record_id}/override",
        json={
            "co2e_kg": 1400.0,
            "reason": "Verified fuel supplier emission certificate",
            "changed_by": "lead.auditor",
        },
    )
    assert overridden.status_code == 200
    ov_body = overridden.json()
    assert ov_body["is_overridden"] is True
    assert ov_body["calculated_co2e_kg"] == 1329.0
    assert ov_body["override_co2e_kg"] == 1400.0
    assert ov_body["co2e_kg"] == 1400.0

    # Revert the manual override
    reverted = client.post(
        f"/api/emissions/{record_id}/override/revert",
        json={
            "reason": "Certificate was for a different batch",
            "changed_by": "lead.auditor",
        },
    )
    assert reverted.status_code == 200
    rev_body = reverted.json()
    assert rev_body["is_overridden"] is False
    assert rev_body["co2e_kg"] == 1329.0

    # Inspect the record's full audit history
    trail = client.get(f"/api/emissions/{record_id}/audit").json()
    actions = [entry["action"] for entry in trail]
    assert actions[0] == "CREATE"
    assert "OVERRIDE" in actions
    assert actions[-1] == "OVERRIDE_REVERTED"
    assert all(entry["changed_by"] for entry in trail)


def test_overriding_activity_date_reselects_historical_factor(client):
    diesel_id = _activity_id(client, "diesel")

    # Initially entered in 2026 (v5 = 2.658)
    created = client.post(
        "/api/emissions/scope-1",
        json={
            "activity_id": diesel_id,
            "activity_date": "2026-01-15",
            "quantity": 1000,
            "entered_by": "analyst.one",
        },
    ).json()
    record_id = created["id"]
    assert created["factor"]["version"] == 5

    # Correct date back to 2023 (v2 = 2.687)
    updated = client.patch(
        f"/api/emissions/{record_id}/override",
        json={
            "activity_date": "2023-08-15",
            "reason": "Invoice date was misread as 2026 instead of 2023",
            "changed_by": "lead.auditor",
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["factor"]["version"] == 2
    assert body["calculated_co2e_kg"] == 2687.0
    assert body["co2e_kg"] == 2687.0
