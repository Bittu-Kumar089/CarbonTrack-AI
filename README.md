# 🌱 CarbonTrack AI — Carbon Emissions Reporting Platform

<p align="center">

**AI-Assisted Carbon Emissions Monitoring & Analytics**

[🚀 Live Application](https://carbontrack-ai.streamlit.app/) · [💻 GitHub Repository](https://github.com/Bittu-Kumar089/CarbonTrack-AI)

</p>

---

## 🚀 Live Application

**Explore CarbonTrack AI:** https://carbontrack-ai.streamlit.app/

A carbon emissions reporting platform featuring emissions analytics, scope-wise reporting, emission hotspots, monthly trends, emission intensity, and year-over-year comparisons.

> **Note:** The publicly hosted portfolio dashboard uses illustrative sample data, not confidential company records.



## 1. Project Overview

CarbonTrack AI is a Carbon Emissions Reporting Platform designed to help organizations record, calculate, analyze, and visualize greenhouse gas (GHG) emissions.

The platform manages Scope 1, Scope 2, and Scope 3 emission records and provides analytics through an interactive dashboard.

**Emission Calculation Formula:**

GHG Emissions = Activity Data × Emission Factor

## 2. Project Objectives

- Record and manage Scope 1, Scope 2, and Scope 3 emissions.
- Calculate emissions using emission factors.
- Provide emission hotspot analysis.
- Display monthly emission trends.
- Support emission intensity and year-over-year analysis.
- Maintain audit logs for important data operations.
- Identify emission-factor data quality limitations.
- Provide a dashboard for reporting and visualization.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend Framework | FastAPI |
| Frontend | Streamlit |
| Database | SQLite |
| ORM | SQLAlchemy |
| Data Processing | Pandas |
| Data Visualization | Plotly |
| API Testing | Pytest |
| Containerization | Docker |
| Container Management | Docker Compose |
| Version Control | Git and GitHub |

## 4. Main Features

### Emission Management
- Scope 1 emission records.
- Scope 2 emission records.
- Scope 3 company-provided records.
- Emission factor lookup.
- Emission calculation and validation.

### Analytics and Reporting
- Total emission summary.
- Scope-wise emission distribution.
- Emission hotspot analysis.
- Monthly emission trend.
- Emission intensity KPI.
- Year-over-year comparison.

### Data Quality
- Emission-factor validity status.
- Missing historical effective-date identification.
- Pending-review status for unmatched emission factors.
- Separation of company data and illustrative demo analytics.

### Audit and Tracking
- Audit log records.
- Business metric management.
- Emission factor validity updates.

## 5. Project Architecture

The application follows a frontend-backend architecture.

```text
CarbonTrack AI
│
├── frontend/
│   └── app.py
│
├── backend/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── seed_demo_data.py
│   ├── services/
│   └── tests/
│
├── data/
│   ├── raw/
│   └── processed/
│
├── docs/
│
├── tests/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .gitignore
└── README.md
```

## 6. Database Design

The application uses SQLite with SQLAlchemy ORM.

Main database tables:

| Table | Purpose |
|---|---|
| emission_records | Stores emission activity records |
| emission_factors | Stores emission factor information |
| business_metrics | Stores business production metrics |
| audit_logs | Stores audit information |

**Database separation:**

- `carbontrack.db` – Primary company database.
- `carbontrack_demo.db` – Separate illustrative demo database.

Company-provided records are preserved as the primary data source.

## 7. Company Data

The company-provided workbook is:

`GHG Sheet.xlsx`

Imported company data:

| Scope | Records |
|---|---:|
| Scope 1 | 123 |
| Scope 2 | 18 |
| Scope 3 | 120 |
| **Total** | **261** |

The original workbook is maintained separately and is not included in the GitHub repository.

Additional test submissions may increase the live database record count.

## 8. API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Backend health check |
| GET | /api/emissions | Retrieve emission records |
| GET | /api/summary | Scope-wise summary |
| GET | /api/analytics/hotspots | Emission hotspot analysis |
| GET | /api/analytics/monthly-trend | Monthly emission trend |
| GET | /api/analytics/emission-intensity | Demo emission intensity |
| GET | /api/analytics/year-over-year | Demo year-over-year comparison |
| GET | /api/analytics/factor-validity-status | Factor validity summary |
| GET | /api/audit-logs | Retrieve audit logs |
| POST | /api/business-metrics | Add business metric |

Additional endpoints support emission submissions, factor lookup, and factor validity updates.

## 9. Dashboard Visualizations

The dashboard includes:

1. Emission hotspot donut chart.
2. Emission intensity KPI.
3. Monthly emission trend line chart.
4. Year-over-year stacked bar chart.
5. Scope-wise emission summary.
6. Historical emission-factor validity status.

**Data interpretation:** Company-provided records are used for primary reporting. Demo intensity and year-over-year calculations are illustrative and must not be interpreted as verified company performance.

## 10. Data Quality Limitations

- Some emission factor units require scientific verification.
- Historical effective dates are unavailable for the original company emission factors.
- Scope 1 and Scope 2 data is insufficient for reliable year-over-year comparison.
- Actual emission intensity requires verified company production data.
- Demo intensity and year-over-year figures are illustrative only.
- Arithmetic validation does not guarantee scientific correctness.

## 11. Installation and Local Execution

### Step 1: Clone the Repository

```powershell
git clone https://github.com/Bittu-Kumar089/CarbonTrack-AI.git
cd CarbonTrack-AI
```

### Step 2: Create Virtual Environment

```powershell
python -m venv .venv
```

### Step 3: Activate Virtual Environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 4: Install Dependencies

```powershell
pip install -r requirements.txt
```

### Step 5: Start Backend

```powershell
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8010
```

### Step 6: Start Frontend

Open another PowerShell terminal:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run frontend/app.py --server.port 8501
```

### Step 7: Open Application

- Frontend: http://localhost:8501
- Backend API: http://127.0.0.1:8010
- API Documentation: http://127.0.0.1:8010/docs

**Note:** The original company workbook and database are not included in the public repository. Configure the required local data and database before running the complete company-data workflow.

## 12. Docker Deployment

Build and start the application:

```powershell
docker compose up -d --build
```

Check running containers:

```powershell
docker ps
```

Check application logs:

```powershell
docker compose logs -f
```

Access the application:

- Frontend: http://localhost:8501
- Backend: http://localhost:8010
- API Documentation: http://localhost:8010/docs

Stop the application:

```powershell
docker compose down
```

## 13. Testing

Run automated tests:

```powershell
python -m pytest -v
```

The current test suite has passed 15 tests.

## 14. Data Privacy and Repository Safety

- Database files are excluded using `.gitignore`.
- Original company source data is excluded from Git tracking.
- Environment files and secrets are excluded.
- Demo data is maintained separately from company records.
- Original company records must not be overwritten by illustrative data.

## 15. Project Objective

The objective of CarbonTrack AI is to provide a structured platform for greenhouse gas emission reporting, data management, analytics, and visualization.

The system combines backend APIs, database management, data quality checks, and an interactive dashboard to support emission reporting workflows.

## 16. Repository

**GitHub:** https://github.com/Bittu-Kumar089/CarbonTrack-AI

**Project:** CarbonTrack AI – Carbon Emissions Reporting Platform

