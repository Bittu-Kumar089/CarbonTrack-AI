"""Tests for YoY, Emission Intensity, Hotspots, Monthly Trend, and Business Metrics APIs."""


def test_yoy_emissions_returns_both_scopes_and_years(client):
    res = client.get("/api/analytics/yoy?year=2026")
    assert res.status_code == 200
    data = res.json()

    assert data["current_year"] == 2026
    assert data["previous_year"] == 2025
    assert data["unit"] == "kgCO2e"
    assert [s["scope"] for s in data["scopes"]] == [1, 2]
    assert data["total"]["current"] > 0
    assert data["total"]["previous"] > 0
    assert data["total"]["change_pct"] is not None


def test_emission_intensity_sum_and_average_metrics(client):
    # Production metric (summed over 12 months)
    steel = client.get("/api/analytics/intensity?year=2026&metric=Tons%20of%20Steel%20Produced")
    assert steel.status_code == 200
    s_data = steel.json()
    assert s_data["aggregation"] == "sum"
    assert s_data["intensity_unit"] == "kgCO2e/t"
    assert s_data["intensity"] > 0
    assert len(s_data["monthly"]) == 12
    assert s_data["previous"]["year"] == 2025

    # Headcount metric (averaged over 12 months, not summed to ~40,000)
    emp = client.get("/api/analytics/intensity?year=2026&metric=Employees")
    assert emp.status_code == 200
    e_data = emp.json()
    assert e_data["aggregation"] == "average"
    assert 3000 < e_data["metric_value"] < 4000
    assert e_data["intensity_unit"] == "kgCO2e/employee"


def test_emission_hotspots_ranked_and_sum_to_100_percent(client):
    res = client.get("/api/analytics/hotspots?year=2026")
    assert res.status_code == 200
    data = res.json()

    sources = data["sources"]
    assert len(sources) >= 2
    # Sorted descending by co2e_kg
    assert sources[0]["co2e_kg"] >= sources[1]["co2e_kg"]
    assert abs(sum(s["share_pct"] for s in sources) - 100.0) < 0.2
    assert sources[0]["is_major_contributor"] is True


def test_monthly_trend_returns_12_months(client):
    res = client.get("/api/analytics/monthly-trend?year=2026")
    assert res.status_code == 200
    data = res.json()

    assert data["year"] == 2026
    assert len(data["months"]) == 12
    assert all(m["has_data"] for m in data["months"])
    assert all(m["total"] > 0 for m in data["months"])


def test_business_metric_accepts_date_alias_and_audits_upsert(client):
    # Accept "date" as an alias for metric_date
    create_res = client.post(
        "/api/business-metrics",
        json={
            "date": "2024-12-31",
            "metric_name": "Tons of Steel Produced",
            "value": 50000,
            "unit": "t",
            "entered_by": "qa.tester",
        },
    )
    assert create_res.status_code == 201
    assert create_res.json()["metric"]["value"] == 50000

    # Audit log should capture the update to the existing 2024-12-31 metric
    audit = client.get("/api/audit-log?entity_type=business_metric&limit=5").json()
    assert audit["total"] >= 1
    assert audit["items"][0]["new_value"] == 50000
