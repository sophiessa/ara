import os

os.environ["ARA_DATABASE_URL"] = "sqlite://"
os.environ["ARA_JWT_SECRET"] = "test-secret-key-with-32-bytes-min"
os.environ["ARA_OTP_CODE"] = "424242"
os.environ["ARA_MEDIA_DIR"] = "/tmp/ara-test-media"

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from ara.config import get_settings
from ara.db import get_db, install_event_guards
from ara.main import app
from ara.models import Base

get_settings.cache_clear()


@pytest.fixture()
def db(tmp_path) -> Generator[Session, None, None]:
    get_settings.cache_clear()
    os.environ["ARA_MEDIA_DIR"] = str(tmp_path)
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        install_event_guards(connection)
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()

    def override() -> Generator[Session, None, None]:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise

    app.dependency_overrides[get_db] = override
    yield session
    app.dependency_overrides.clear()
    session.close()
    engine.dispose()


@pytest.fixture()
def client(db) -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client
