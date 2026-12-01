"""Health check and error-shape tests."""

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import app


def test_health_ok(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "up"}


def test_health_reports_db_down(client: TestClient) -> None:
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

        def close(self) -> None:
            pass

    app.dependency_overrides[get_db] = lambda: BrokenSession()
    resp = client.get("/health")
    assert resp.status_code == 503
    assert resp.json()["database"] == "down"


def test_unknown_route_uses_consistent_error_shape(client: TestClient) -> None:
    resp = client.get("/does-not-exist")
    assert resp.status_code == 404
    assert set(resp.json()["error"]) == {"code", "message", "details"}


def test_unhandled_exception_returns_generic_500(client: TestClient, auth_headers: dict) -> None:
    class ExplodingDecoder:
        def decode(self, vin: str) -> None:
            raise RuntimeError("secret internals")

    from app.api.deps import get_vin_decoder

    app.dependency_overrides[get_vin_decoder] = lambda: ExplodingDecoder()
    resp = client.get("/vehicles/decode/1HGCM82633A004352", headers=auth_headers)
    assert resp.status_code == 500
    assert resp.json()["error"]["code"] == "internal_error"
    assert "secret" not in resp.text
