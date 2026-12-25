"""SQLAlchemy database setup for SQLite (foundation stage)."""

from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from samiksha.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all Samiksha ORM models (populated in Stage 2)."""


def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def create_db_engine(database_url: str | None = None) -> Engine:
    url = database_url or get_settings().database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    eng = create_engine(url, connect_args=connect_args, future=True)
    if url.startswith("sqlite"):
        event.listen(eng, "connect", _configure_sqlite_pragmas)
    return eng


engine: Engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine: Engine | None = None) -> None:
    """Create tables declared on Base metadata (Alembic manages versioned migrations)."""
    import samiksha.models  # noqa: F401 - register all ORM tables on Base.metadata

    Base.metadata.create_all(bind=target_engine or engine)


def check_db_health(target_engine: Engine | None = None) -> dict:
    """Execute a lightweight SELECT 1 check against the configured database."""
    eng = target_engine or engine
    try:
        with eng.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar_one()
        return {"connected": result == 1, "dialect": eng.dialect.name, "error": None}
    except Exception as exc:  # pragma: no cover - defensive runtime check
        return {"connected": False, "dialect": eng.dialect.name, "error": str(exc)}
