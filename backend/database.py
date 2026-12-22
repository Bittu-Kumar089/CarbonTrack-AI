
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.models import Base

# SQLite database location
DATABASE_URL = "sqlite:///./carbontrack.db"

# Create database engine
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

# Create database session
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# Create all database tables
def create_tables():
    Base.metadata.create_all(bind=engine)


# Database session dependency for FastAPI
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
