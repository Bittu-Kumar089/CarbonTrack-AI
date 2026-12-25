from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from backend import config


class Base(DeclarativeBase):
    pass


def build_engine(url: str):
    if not url.startswith("sqlite"):
        return create_engine(url, pool_pre_ping=True)

    options = {"connect_args": {"check_same_thread": False}}
    if url in ("sqlite://", "sqlite:///:memory:"):
        # An in-memory database only exists inside one connection, so every
        # session has to share that connection. The test-suite relies on this.
        options["poolclass"] = StaticPool

    engine = create_engine(url, **options)

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record):
        # SQLite ships with foreign-key enforcement switched off.
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()

    return engine


engine = build_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    """FastAPI dependency - one session per request, always closed afterwards.

    Nothing is committed unless the endpoint calls commit() itself, so an
    exception half-way through a request leaves the database untouched.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables() -> None:
    from backend import models  # noqa: F401 - importing registers the tables

    Base.metadata.create_all(bind=engine)


def drop_tables() -> None:
    from backend import models  # noqa: F401

    Base.metadata.drop_all(bind=engine)
