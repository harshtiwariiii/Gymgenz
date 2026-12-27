from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import get_settings

settings = get_settings()
if settings.database_url.startswith("sqlite"):
    engine = create_engine(settings.database_url, connect_args={"check_same_thread": False}, future=True)
else:
    # pool_pre_ping: a connection the database (or a firewall) closed while idle is
    # replaced before use instead of failing the first request after a quiet spell.
    engine = create_engine(settings.database_url, future=True, pool_pre_ping=True, pool_recycle=1800, pool_size=5, max_overflow=10)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
