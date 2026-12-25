"""Runtime settings.

Everything can be overridden with an environment variable, but the defaults are
chosen so that `uvicorn backend.main:app` just works on a fresh checkout.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _flag(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


# SQLite keeps the prototype dependency-free. Any SQLAlchemy URL works here,
# e.g. postgresql+psycopg://user:pass@db/carbontrack for a real deployment.
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'carbontrack.db').as_posix()}",
)

# Load the master data + sample history the first time the app starts
# against an empty database.
SEED_ON_STARTUP = _flag("SEED_ON_STARTUP", "true")

SEED_DATA_DIR = BASE_DIR / "backend" / "seed_data"
FRONTEND_DIR = BASE_DIR / "frontend"
