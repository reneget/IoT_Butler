"""Test fixtures for the DataBase service.

The suite runs against SQLite in memory: the models use a portable list type
(:class:`DataBase.models.types.IntList`), so no PostgreSQL container is needed.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator

import pytest

# Must be set before any service module is imported: configuration fails fast.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["LOG_FILE"] = os.path.join(tempfile.gettempdir(), "iot-butler-tests", "database.log")
os.environ["LOG_LEVEL"] = "WARNING"

from fastapi.testclient import TestClient
from main import app
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from DataBase.core.db_connection import Base, build_session_factory, get_db

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = build_session_factory(engine)


@pytest.fixture(autouse=True)
def _schema() -> Iterator[None]:
    """Give every test a clean schema."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session() -> Iterator[Session]:
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client() -> Iterator[TestClient]:
    """TestClient wired to the in-memory database."""

    def _override() -> Iterator[Session]:
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
