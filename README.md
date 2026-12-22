

# CarbonTrack AI – Carbon Emissions Reporting Platform



## Project Overview



CarbonTrack AI is a carbon emissions reporting platform designed to organize business activity data, calculate greenhouse gas emissions, and visualize carbon footprint information.



GHG Emissions = Activity Data × Emission Factor



## Technology Stack



\- Python

\- FastAPI

\- SQLAlchemy

\- SQLite

\- Pandas

\- Streamlit

\- Plotly

\- Docker and Docker Compose

\- Pytest



## Main Features



\- Scope 1, Scope 2 and Scope 3 emissions records.

\- Emissions calculation and arithmetic validation.

\- Emissions summary and hotspot analysis.

\- Monthly Scope 3 emissions trend.

\- Emission factor validity status.

\- Audit logging.

\- REST APIs with Swagger documentation.

\- Interactive Streamlit dashboard.

\- Docker-based deployment.



## Database Tables



1\. emission\_factors

2\. emission\_records

3\. audit\_logs

4\. business\_metrics



## Source Dataset



| Scope | Records |

|---|---:|

| Scope 1 | 123 |

| Scope 2 | 18 |

| Scope 3 | 120 |

| Total | 261 |



## Run Locally



Install dependencies:



```powershell

pip install -r requirements.txt

```



Start backend:



```powershell

python -m uvicorn backend.main:app --host 127.0.0.1 --port 8010

```



Start frontend in another terminal:



```powershell

python -m streamlit run frontend/app.py

```



## Run with Docker



```powershell

docker compose build

docker compose up -d

docker compose ps

```



Stop containers:



```powershell

docker compose down

```



## Application URLs



\- Dashboard: http://localhost:8501

\- Backend: http://localhost:8010

\- Swagger API Docs: http://localhost:8010/docs

\- Health Check: http://localhost:8010/health



## API Endpoints



\- GET /health

\- GET /api/emissions

\- GET /api/summary

\- GET /api/analytics/hotspots

\- GET /api/analytics/monthly-trend

\- GET /api/analytics/emission-intensity

\- GET /api/analytics/year-over-year

\- PUT /api/emission-factors/{factor\_id}/validity

\- POST /api/business-metrics

\- GET /api/audit-logs

\- GET /api/analytics/factor-validity-status



## Run Tests



```powershell

python -m pytest -v

```



## Data Quality Limitations



\- Some emission factor unit labels require verification.

\- Historical emission factor validity dates were not supplied.

\- Scope 1 and Scope 2 calendar-year information is insufficient for reliable year-over-year comparison.

\- Verified production data is required for emission intensity calculations.

\- Arithmetic validation does not independently establish scientific correctness.



## Data Privacy



Raw source workbooks, processed datasets, database files, virtual environments and logs are excluded from Git version control.



\*\*Project: CarbonTrack AI\*\*




