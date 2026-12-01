"""Authentication tests."""

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from tests.conftest import register_and_login


def test_register_success(client: TestClient) -> None:
    resp = client.post(
        "/auth/register", json={"email": "New@Example.com", "password": "password123"}
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "new@example.com"
    assert "password" not in body and "hashed_password" not in body


def test_register_duplicate_email(client: TestClient) -> None:
    payload = {"email": "dup@example.com", "password": "password123"}
    assert client.post("/auth/register", json=payload).status_code == 201
    resp = client.post("/auth/register", json=payload)
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


def test_register_validation_errors(client: TestClient) -> None:
    resp = client.post("/auth/register", json={"email": "not-an-email", "password": "short"})
    assert resp.status_code == 422
    body = resp.json()["error"]
    assert body["code"] == "validation_error"
    assert {d["field"] for d in body["details"]} == {"email", "password"}


def test_login_returns_jwt(client: TestClient) -> None:
    register_and_login(client, "login@example.com")
    resp = client.post(
        "/auth/login", data={"username": "login@example.com", "password": "s3cretpass!"}
    )
    assert resp.status_code == 200
    assert resp.json()["token_type"] == "bearer"
    assert resp.json()["access_token"].count(".") == 2


def test_login_wrong_password(client: TestClient) -> None:
    register_and_login(client, "wrong@example.com")
    resp = client.post(
        "/auth/login", data={"username": "wrong@example.com", "password": "nope-nope"}
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


def test_login_unknown_user(client: TestClient) -> None:
    resp = client.post(
        "/auth/login", data={"username": "ghost@example.com", "password": "whatever1"}
    )
    assert resp.status_code == 401


def test_protected_route_requires_token(client: TestClient) -> None:
    resp = client.get("/vehicles")
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == "Bearer"


def test_invalid_token_rejected(client: TestClient) -> None:
    resp = client.get("/vehicles", headers={"Authorization": "Bearer not.a.token"})
    assert resp.status_code == 401


def test_token_for_deleted_user_rejected(client: TestClient) -> None:
    token = create_access_token("99999")
    resp = client.get("/vehicles", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401
