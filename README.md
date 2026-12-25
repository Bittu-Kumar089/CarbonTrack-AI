# CarbonTrack

A Greenhouse Gas (GHG) Protocol emissions tracking and reporting prototype for **Scope 1 (direct)** and **Scope 2 (purchased energy)** activities. It handles versioned historical emission factors, business-metric intensity calculations, manual overrides with an audit trail, and an interactive web dashboard.

## Architecture & Tech Stack

```mermaid
flowchart LR
    Browser["Web Dashboard<br/>(HTML / CSS / JS + Chart.js)"]
    API["FastAPI Backend<br/>(REST API + Static Files)"]
    Services["Domain Services<br/>Calculator, Factor Versioning,<br/>Overrides, Audit, Analytics"]
    DB[("SQLite / PostgreSQL<br/>via SQLAlchemy")]
    Seed["Seed CSVs<br/>(Activities, Factors,<br/>History & Metrics)"]

    Browser <-->|"JSON over HTTP (/api/*)"| API
    API --> Services
    Services <--> DB
    Seed -->|"Loaded on first startup"| DB
```

| Layer | Stack | Notes |
|---|---|---|
| Backend API | FastAPI + Pydantic v2 | Request validation, OpenAPI docs at `/docs`, and clean split between routes and service logic. |
| Database & ORM | SQLAlchemy 2.0 + SQLite | Works out of the box locally and in Docker. Set `DATABASE_URL` to a PostgreSQL URI to switch databases without changing code. |
| Frontend | Vanilla HTML/CSS/JS + Chart.js | Served directly by FastAPI on port `8000` so everything runs in one container with no separate build step or CORS setup. |
| Tests | Pytest + FastAPI `TestClient` | Runs against an in-memory SQLite database to verify factor versioning, overrides, audit logging, and analytics calculations. |
| Deployment | Docker & Docker Compose | Single-command build and run with a named volume for SQLite persistence. |

## Data Model

All emissions are stored in **kgCO2e** and converted to **tCO2e** on charts where totals are large.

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

### Design Notes

- **Date-aware factor lookup:** `emission_factors` keeps versioned rows with inclusive `valid_from` and `valid_to` dates (including expired 2022-2025 factors). When a new emission record is submitted, the calculator looks up the factor that was valid on `activity_date` rather than using the latest row.
- **Audited manual overrides:** `emission_records` keeps `calculated_co2e_kg` separate from `override_co2e_kg` and the effective `co2e_kg`. Every override or revert requires a `reason` and `changed_by`, and writes field-level entries to `audit_log` in the same transaction.
- **Intensity denominators:** `business_metrics` supports both cumulative metrics (`aggregation = "sum"`, like *Tons of Steel Produced*) and point-in-time metrics (`aggregation = "average"`, like *Employees*).

## API Reference

Swagger UI is available at `http://localhost:8000/docs` once the server is running.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check |
| `GET` | `/api/activities` | List master activities (optional `scope` filter) |
| `GET` | `/api/factors` | List versioned emission factors (`active`, `expired`, `upcoming`) |
| `GET` | `/api/factors/resolve` | Preview the factor valid for an `activity_id` on `on_date` |
| `POST` | `/api/factors` | Publish a new factor version (closes the previous open version) |
| `POST` | `/api/emissions/scope-1` | Log a Scope 1 (direct) emission record |
| `POST` | `/api/emissions/scope-2` | Log a Scope 2 (purchased energy) emission record |
| `GET` | `/api/emissions` | Query emission records (`scope`, `year`, `overridden`) |
| `PATCH` | `/api/emissions/{id}/override` | Override quantity, date, or `co2e_kg` (audited) |
| `POST` | `/api/emissions/{id}/override/revert` | Revert a manual `co2e_kg` override back to calculated value |
| `GET` | `/api/emissions/{id}/audit` | Change history for one emission record |
| `POST` | `/api/business-metrics` | Create or update a business metric (accepts `date` or `metric_date`) |
| `GET` | `/api/analytics/yoy` | Year-over-Year Scope 1 & 2 totals |
| `GET` | `/api/analytics/intensity` | Emission intensity (`kgCO2e / unit` of business metric) |
| `GET` | `/api/analytics/hotspots` | Top emission sources ranked with cumulative Pareto share |
| `GET` | `/api/analytics/monthly-trend` | Monthly emissions breakdown across the year |
| `GET` | `/api/audit-log` | Global append-only audit trail |

## Dashboard Views

The web app at `http://localhost:8000` is driven by the analytics endpoints and includes:

1. **Year-over-Year Stacked Bar Chart:** Compares Scope 1 and Scope 2 totals between the selected year and the prior year.
2. **Emission Hotspot Donut Chart:** Shows percentage share by source alongside a Pareto breakdown table highlighting top 80% contributors.
3. **Emission Intensity KPI Card:** Displays `kgCO2e / unit` (switchable between *Tons of Steel Produced* and *Employees*) with YoY change.
4. **Monthly Trend Line Chart:** Tracks Scope 1, Scope 2, and combined monthly emissions across all 12 months.

Other tabs cover Scope 1 & 2 data entry (with live historical factor preview), business metric entry, inline manual overrides, factor version publishing, and the audit log.

## Getting Started

### Using Docker

```bash
docker compose up --build -d
```

Open `http://localhost:8000` in your browser (API docs at `http://localhost:8000/docs`).

To stop the container:

```bash
docker compose down
```

### Local Python Setup

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the server (creates tables and seeds sample data on first start)
uvicorn backend.main:app --reload --port 8000
```

To reset and re-seed the local SQLite database:

```bash
python -m backend.seed --reset
```

## Running Tests

```bash
pytest -v
```
