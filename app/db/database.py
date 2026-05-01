"""
Database configuration and session management.

Provides:
- SQLAlchemy engine configured from settings
- SessionLocal factory for creating database sessions
- Base declarative base for ORM models
- get_db() dependency for FastAPI dependency injection
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass


# ---------------------------------------------------------------------------
# SQLAlchemy engine and session factory (lazy initialisation)
# ---------------------------------------------------------------------------
# The engine and session factory are created on first access so that importing
# this module does not immediately attempt a database connection.  This makes
# unit tests that mock get_db() easier to write without requiring a live DB.

_engine = None
_SessionLocal = None


def _get_engine():
    """Return (and lazily create) the SQLAlchemy engine."""
    global _engine
    if _engine is None:
        _engine = create_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,
        )
    return _engine


def _get_session_factory():
    """Return (and lazily create) the SessionLocal factory."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=_get_engine(),
        )
    return _SessionLocal


# ---------------------------------------------------------------------------
# FastAPI dependency
# ---------------------------------------------------------------------------


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for use in FastAPI dependency injection.

    Opens a new session, yields it to the caller, and ensures the session
    is closed when the request is complete (even if an exception occurs).

    Yields:
        Session: An active SQLAlchemy database session.
    """
    SessionLocal = _get_session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
