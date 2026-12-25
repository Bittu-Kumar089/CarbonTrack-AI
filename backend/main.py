from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend import config
from backend.database import SessionLocal, create_tables
from backend.errors import DomainError
from backend.routers import analytics, audit, emissions, master_data, metrics
from backend.seed import seed_database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_tables()
    if config.SEED_ON_STARTUP:
        with SessionLocal() as db:
            seed_database(db)
    yield


app = FastAPI(
    title="CarbonTrack API",
    version="2.0.0",
    description=(
        "Track, calculate and report Scope 1 & 2 greenhouse-gas emissions using "
        "versioned, date-aware emission factors. All emission values are kgCO2e."
    ),
    lifespan=lifespan,
)


@app.exception_handler(DomainError)
async def handle_domain_error(_request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.get("/api/health", tags=["Meta"])
def health():
    return {"status": "ok"}


app.include_router(master_data.router)
app.include_router(emissions.router)
app.include_router(metrics.router)
app.include_router(analytics.router)
app.include_router(audit.router)

# The single-page frontend is plain HTML/JS, so the API serves it directly -
# one container, one port, no CORS to configure. Mounted last so /api and
# /docs routes win.
if config.FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
