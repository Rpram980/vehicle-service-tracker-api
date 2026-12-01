"""Shared fixtures: isolated test database, API client, fake NHTSA decoder."""

import os
from collections.abc import Iterator

# Settings must be in place before the app package is imported.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/vehicle_tracker_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "30")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

import app.models  # noqa: E402, F401
from app.api.deps import get_vin_decoder  # noqa: E402
from app.core.exceptions import InvalidVINError  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas.vehicle import VinDecodeResult  # noqa: E402

VALID_VIN = "1HGCM82633A004352"
OTHER_VIN = "5YJSA1E26HF000337"


def _ensure_database_exists(url: str) -> None:
    """Create the (separate) Postgres test database if it does not exist yet."""
    parsed = make_url(url)
    if not parsed.get_backend_name().startswith("postgresql"):
        return
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            exists = conn.exec_driver_sql(
                "SELECT 1 FROM pg_database WHERE datname = %s", (parsed.database,)
            ).scalar()
            if not exists:
                conn.exec_driver_sql(f'CREATE DATABASE "{parsed.database}"')
    except SQLAlchemyError:
        pass  # let the real connection attempt below surface a clear error
    finally:
        admin.dispose()


class FakeDecoder:
    """Stands in for the NHTSA client so tests never touch the network."""

    def decode(self, vin: str) -> VinDecodeResult:
        """Return canned data for the known VIN, otherwise behave like an undecodable VIN."""
        if vin.upper() == VALID_VIN:
            return VinDecodeResult(
                vin=VALID_VIN, make="Honda", model="Accord", year=2003, body_type="Sedan/Saloon"
            )
        if vin.upper() == OTHER_VIN:
            return VinDecodeResult(
                vin=OTHER_VIN, make="Tesla", model="Model S", year=2017, body_type="Hatchback"
            )
        raise InvalidVINError("NHTSA could not decode this VIN")


@pytest.fixture(scope="session")
def engine():
    """Create the schema once per session in the dedicated test database."""
    _ensure_database_exists(TEST_DATABASE_URL)
    test_engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)
    yield test_engine
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture
def db_session(engine) -> Iterator[Session]:
    """A session on the test DB; all rows are wiped after each test."""
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    yield session
    session.close()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """TestClient wired to the test DB and the fake NHTSA decoder."""
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_vin_decoder] = lambda: FakeDecoder()
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, email: str, password: str = "s3cretpass!") -> dict:
    """Register a user and return an Authorization header for them."""
    resp = client.post("/auth/register", json={"email": email, "password": password})
    assert resp.status_code == 201, resp.text
    resp = client.post("/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def auth_headers(client: TestClient) -> dict:
    """Headers for a freshly registered user (alice)."""
    return register_and_login(client, "alice@example.com")


@pytest.fixture
def other_headers(client: TestClient) -> dict:
    """Headers for a second user (bob)."""
    return register_and_login(client, "bob@example.com")


@pytest.fixture
def vehicle(client: TestClient, auth_headers: dict) -> dict:
    """A vehicle owned by alice."""
    resp = client.post(
        "/vehicles",
        json={"make": "Toyota", "model": "Corolla", "year": 2018, "vin": OTHER_VIN},
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()
