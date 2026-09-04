"""Database engine, session factory, and schema bootstrap.

Why: single DB access point. Enables SQLite WAL for concurrent reader/writer
(Streamlit dashboard + worker process) per Section 7.
"""
from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from src.config.settings import Settings
from src.domain.models import Base

_engine = None
_session_factory: sessionmaker | None = None


def get_engine(settings: Settings):
    """Return the (cached) SQLAlchemy engine for the configured database URL."""
    global _engine
    if _engine is not None:
        return _engine

    connect_args: dict = {}
    if settings.database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}

    _engine = create_engine(
        settings.database_url,
        connect_args=connect_args,
        future=True,
    )

    if settings.database_url.startswith("sqlite"):
        @event.listens_for(_engine, "connect")
        def _set_sqlite_pragma(dbapi_conn, _record):  # noqa: ANN001
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

    return _engine


def get_session_factory(settings: Settings) -> sessionmaker:
    """Return the (cached) session factory bound to the engine."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(settings),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
    return _session_factory


def init_db(settings: Settings) -> None:
    """Create all tables if they do not yet exist."""
    engine = get_engine(settings)
    Base.metadata.create_all(engine)


def new_session(settings: Settings) -> Session:
    """Open a new SQLAlchemy session."""
    return get_session_factory(settings)()
