# CarbonTrack

CarbonTrack is a GHG Protocol emissions reporting and analytics platform built around a steel plant's **Scope 1 (direct)** and **Scope 2 (purchased energy)** inventory.

The main goal while building it was getting the accounting details right: picking the exact emission factor that was valid on the date an activity happened (not just whatever factor is newest), keeping manual overrides non-destructive with a full audit log, and tying emissions to real business metrics like tonnes of steel produced and headcount.

## Stack & Architecture

```mermaid
flowchart LR
    Browser["Web App<br/>(HTML, CSS, JS + Chart.js)"]
    API["FastAPI Server<br/>(REST API + Static UI)"]
    Services["Core Logic<br/>Calculator, Factor Versioning,<br/>Overrides, Audit, Analytics"]
    DB[("SQLite / PostgreSQL<br/>(SQLAlchemy 2.0)")]
    Seed["Seed CSVs<br/>(Activities, Factors,<br/>Metrics & History)"]

    Browser <-->|"/api/* JSON"| API
    API --> Services
    Services <--> DB
    Seed -->|"Loaded on first start"| DB
```

Why this stack:
- **FastAPI + Pydantic v2:** keeps request validation tight and gives interactive API docs at `/docs` for free. Route handlers stay thin and call into `backend/services/`.
- **SQLAlchemy 2.0 + SQLite:** runs with zero external setup locally and inside Docker. Switching to PostgreSQL is just changing `DATABASE_URL`.
- **Vanilla HTML/CSS/JS + Chart.js:** FastAPI serves the `frontend/` folder directly on port `8000`, so the whole app ships in one container with no separate frontend build step or CORS headaches.
- **Pytest:** tests run against an isolated in-memory SQLite database so every run is fast and repeatable.

## Database Schema

All emissions are stored in **kgCO2e** and shown in **tCO2e** on charts where the numbers get large.

```mermaid
erDiagram
    activities ||--o{ emission_factors : "has versions"
    activities ||--o{ emission_records : "logged for"
    emission_factors ||--o{ emission_records : "applied to"

    activities {
        int id PK
        string code UK
        string name
        int scope "1, 2, or 3"
        string category
        string unit
    }

    emission_factors {
        int id PK
        int activity_id FK
        int version
        numeric co2e_per_unit
        string unit
        string source
        date valid_from
        date valid_to "NULL if active"
    }

    emission_records {
        int id PK
        int activity_id FK
        int factor_id FK
        date activity_date
        numeric quantity
        numeric factor_value "snapshot"
        numeric calculated_co2e_kg
        numeric override_co2e_kg "nullable"
        numeric co2e_kg "effective reported value"
        string facility
        string entered_by
    }

    audit_log {
        int id PK
        string entity_type
        int entity_id
        string action
        string field_name
        text old_value
        text new_value
        text reason
        string changed_by
        datetime changed_at
    }

    business_metrics {
        int id PK
        date metric_date
        string metric_name
        numeric value
        string unit
        string aggregation "sum | average"
    }
```

How the core logic works:
- **Historical accuracy:** every row in `emission_factors` has an inclusive `valid_from` and `valid_to` window (including expired 2022-2025 versions). When an activity is submitted, the calculator looks up the version active on `activity_date`. If someone logs a 2023 diesel invoice today, it uses the 2023 DEFRA factor, not 2026's.
- **Manual overrides & audit trail:** `emission_records` keeps `calculated_co2e_kg` untouched alongside `override_co2e_kg` and the effective `co2e_kg`. Any override or revert requires a `reason` and `changed_by`, and writes field-level entries to `audit_log` inside the same database transaction.
- **Business metric aggregation:** `business_metrics` tracks whether a metric should be summed across a period (`Tons of Steel Produced` -> `sum`) or averaged (`Employees` -> `average`) so yearly headcount doesn't accidentally get multiplied by 12.

## Seed Data (Central Steel Plant)

The sample data in `backend/seed_data/` is modelled on the **Central Steel Plant** GHG workbook (Pellet Plant, DRI kilns, SMS, Rolling Mill, EAF, and Utilities):
- **9 master activities** across Scope 1 (Bituminous Coal, Natural Gas, Furnace Oil, LPG, Diesel, Limestone calcination, Refrigerant R-410A) and Scope 2 (Grid Electricity, Purchased Steam).
- **31 versioned emission factors** (IPCC 2006, DEFRA 2022-2026, CEA India FY2022-27 grid factors, and supplier lab analyses), including expired past-year versions.
- **3 years of monthly activity data (2024-2026)** plus monthly `Tons of Steel Produced` (~45k-50k t/month) and `Employees` figures.
- On startup, `backend/seed.py` pushes the sample activity rows through the actual calculation engine rather than inserting pre-computed totals.

## API Endpoints

Full interactive Swagger docs are at `http://localhost:8000/docs`.

- `GET /api/health` — basic health check
- `GET /api/activities` — list master activities (filter by `scope`)
- `GET /api/factors` — list versioned factors (`status=active|expired|upcoming`)
- `GET /api/factors/resolve` — preview which factor applies for an `activity_id` on `on_date`
- `POST /api/factors` — publish a new factor version (auto-closes the previous open version)
- `POST /api/emissions/scope-1` — record a Scope 1 emission
- `POST /api/emissions/scope-2` — record a Scope 2 emission
- `GET /api/emissions` — list/filter emission records (`scope`, `year`, `overridden`)
- `PATCH /api/emissions/{id}/override` — override quantity, date, or `co2e_kg` (logged to `audit_log`)
- `POST /api/emissions/{id}/override/revert` — drop a manual override and fall back to the calculated value
- `GET /api/emissions/{id}/audit` — full change history for a single record
- `POST /api/business-metrics` — add or update a business metric (accepts `date` or `metric_date`)
- `GET /api/analytics/yoy` — Year-over-Year Scope 1 & 2 comparison
- `GET /api/analytics/intensity` — emission intensity (`kgCO2e / unit` of business metric)
- `GET /api/analytics/hotspots` — emissions broken down by source with Pareto cumulative share
- `GET /api/analytics/monthly-trend` — 12-month emissions trend
- `GET /api/audit-log` — global append-only audit log

## Dashboard

Opening `http://localhost:8000` loads the single-page dashboard backed by the analytics endpoints:
- **KPI strip:** Total emissions, Scope 1, Scope 2, and **Emission Intensity** (`kgCO2e/t` of steel or `kgCO2e/employee`) with YoY deltas.
- **Year-over-Year Stacked Bar Chart:** compares Scope 1 and Scope 2 totals against the prior year.
- **Emissions by Source Donut Chart + Pareto Table:** shows each source's percentage share and flags the top 80% contributors.
- **Monthly Trend Line Chart:** plots monthly Scope 1, Scope 2, and combined emissions across the year.
- **Workflow tabs:** Submit Data (Scope 1/2 form with live historical factor preview + business metrics form), Records & Overrides, Emission Factors, and Audit Trail.

## Running Locally

### Option 1: Docker

```bash
docker compose up --build -d
```

Then open `http://localhost:8000` (API docs at `http://localhost:8000/docs`).

To stop:

```bash
docker compose down
```

### Option 2: Local Python

```bash
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

If you want to wipe and re-seed the local SQLite database:

```bash
python -m backend.seed --reset
```

## Running Tests

```bash
pytest -v
```
