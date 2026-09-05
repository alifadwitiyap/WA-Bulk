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


_db_initialized: set[tuple[int, str]] = set()
"""(id(engine), database_url) pairs that have been initialized.

Why keyed by both: get_engine() module-caches a single engine for the
process lifetime — fine for production (one URL) but wrong for tests
which spin up multiple tmp_path DBs and call init_db with different URLs
but the same engine. The compound key lets us skip work for an
(engine, URL) pair we've already initialized, while still creating
tables in a fresh DB.

The original implementation called create_all on every call (~2-5ms each)
because it couldn't tell when it was safe to skip.
"""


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
    """Create all tables if they do not yet exist.

    Performance: gated per-(engine, URL) (see _db_initialized). After
    the first call for a given pair, subsequent calls are a cheap set lookup.
    """
    engine = get_engine(settings)
    key = (id(engine), settings.database_url)
    if key in _db_initialized:
        return
    Base.metadata.create_all(engine)
    _db_initialized.add(key)


def _reset_engine_cache_for_tests() -> None:
    """Test helper: clear the module-cached engine and init set.

    Tests that create a new DB (via tmp_path) need a fresh engine to
    actually open the new file. Production code should never call this.
    """
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
    _db_initialized.clear()


def new_session(settings: Settings) -> Session:
    """Open a new SQLAlchemy session."""
    return get_session_factory(settings)()
