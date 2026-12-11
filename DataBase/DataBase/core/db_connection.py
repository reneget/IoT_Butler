"""Database engine, session factory and the request-scoped session dependency."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from log.config import logger
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from configurations import main_config

BASE_MODEL: Any = declarative_base()


def create_engine_from_url(url: str, **options: Any):
    """Create a tuned engine for ``url``.

    SQLite (used by the test suite) does not support pool sizing arguments and
    needs ``check_same_thread=False`` when a session is shared across threads.
    """
    defaults: dict[str, Any] = {"echo": options.pop("echo", False), "future": True}
    if url.startswith("sqlite"):
        defaults["connect_args"] = {"check_same_thread": False}
    else:
        defaults.update(
            pool_pre_ping=True,
            pool_size=options.pop("pool_size", main_config.db.pool_size),
            pool_recycle=options.pop("pool_recycle", main_config.db.pool_recycle_s),
        )
    return create_engine(url, **defaults)


def build_session_factory(engine) -> sessionmaker[Session]:
    """Session factory that does not expire objects on commit.

    ``expire_on_commit=False`` lets a route serialise a model after the
    repository committed it, without an extra SELECT (and without a failed
    refresh once the session is closed).
    """
    return sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


engine = create_engine_from_url(main_config.db.url, echo=main_config.db.echo)
SessionLocal: sessionmaker[Session] = build_session_factory(engine)
Base = BASE_MODEL


def get_db() -> Iterator[Session]:
    """Yield a session and always close it; roll back a failed unit of work."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database(db: Session) -> bool:
    """Return ``True`` when a trivial query succeeds."""
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.error("Database health check failed", exc_info=True)
        return False


def create_tables() -> None:
    """Create every table declared on ``Base`` (tests and first-time setup).

    Production runs Alembic (``alembic upgrade head``); this helper exists so a
    test database can be built without a migration round-trip.
    """
    Base.metadata.create_all(bind=engine)
