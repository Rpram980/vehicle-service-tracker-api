"""Vehicle endpoint tests: CRUD, permissions, VIN handling."""

from fastapi.testclient import TestClient

from app.api.deps import get_vin_decoder
from app.core.exceptions import ExternalServiceTimeoutError
from app.main import app
from tests.conftest import OTHER_VIN, VALID_VIN


def test_create_and_get_vehicle(client: TestClient, auth_headers: dict) -> None:
    resp = client.post(
        "/vehicles",
        json={"make": "Ford", "model": "Focus", "year": 2015, "vin": VALID_VIN.lower()},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    created = resp.json()
    assert created["vin"] == VALID_VIN  # normalised to upper case
    fetched = client.get(f"/vehicles/{created['id']}", headers=auth_headers)
    assert fetched.status_code == 200
    assert fetched.json()["make"] == "Ford"


def test_create_with_vin_autofill(client: TestClient, auth_headers: dict) -> None:
    resp = client.post(
        "/vehicles", json={"vin": VALID_VIN, "auto_fill_from_vin": True}, headers=auth_headers
    )
    assert resp.status_code == 201
    body = resp.json()
    assert (body["make"], body["model"], body["year"]) == ("Honda", "Accord", 2003)
    assert body["body_type"] == "Sedan/Saloon"


def test_autofill_keeps_user_supplied_values(client: TestClient, auth_headers: dict) -> None:
    resp = client.post(
        "/vehicles",
        json={"vin": VALID_VIN, "auto_fill_from_vin": True, "model": "Accord EX"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    assert resp.json()["model"] == "Accord EX"
    assert resp.json()["make"] == "Honda"


def test_autofill_requires_vin(client: TestClient, auth_headers: dict) -> None:
    resp = client.post("/vehicles", json={"auto_fill_from_vin": True}, headers=auth_headers)
    assert resp.status_code == 422


def test_make_and_model_required_without_autofill(client: TestClient, auth_headers: dict) -> None:
    resp = client.post("/vehicles", json={"year": 2020}, headers=auth_headers)
    assert resp.status_code == 422


def test_invalid_vin_format_rejected(client: TestClient, auth_headers: dict) -> None:
    resp = client.post(
        "/vehicles", json={"make": "A", "model": "B", "vin": "BADVIN"}, headers=auth_headers
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["details"][0]["field"] == "vin"


def test_duplicate_vin_conflict(
    client: TestClient, auth_headers: dict, other_headers: dict
) -> None:
    payload = {"make": "Ford", "model": "Focus", "vin": VALID_VIN}
    assert client.post("/vehicles", json=payload, headers=auth_headers).status_code == 201
    resp = client.post("/vehicles", json=payload, headers=other_headers)
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


def test_list_vehicles_is_scoped_and_paginated(
    client: TestClient, auth_headers: dict, other_headers: dict
) -> None:
    for i in range(3):
        client.post("/vehicles", json={"make": "Mazda", "model": f"M{i}"}, headers=auth_headers)
    client.post("/vehicles", json={"make": "Kia", "model": "Rio"}, headers=other_headers)

    page = client.get("/vehicles?limit=2&offset=0", headers=auth_headers).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    rest = client.get("/vehicles?limit=2&offset=2", headers=auth_headers).json()
    assert len(rest["items"]) == 1
    assert client.get("/vehicles", headers=other_headers).json()["total"] == 1


def test_cannot_access_other_users_vehicle(
    client: TestClient, vehicle: dict, other_headers: dict
) -> None:
    url = f"/vehicles/{vehicle['id']}"
    assert client.get(url, headers=other_headers).status_code == 404
    assert client.put(url, json={"make": "Hacked"}, headers=other_headers).status_code == 404
    assert client.delete(url, headers=other_headers).status_code == 404


def test_update_vehicle(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    resp = client.put(f"/vehicles/{vehicle['id']}", json={"year": 2020}, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["year"] == 2020
    assert resp.json()["make"] == "Toyota"  # untouched


def test_update_vin_to_existing_conflicts(
    client: TestClient, vehicle: dict, auth_headers: dict
) -> None:
    other = client.post(
        "/vehicles", json={"make": "Ford", "model": "Focus", "vin": VALID_VIN}, headers=auth_headers
    ).json()
    resp = client.put(f"/vehicles/{other['id']}", json={"vin": OTHER_VIN}, headers=auth_headers)
    assert resp.status_code == 409


def test_delete_vehicle(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    url = f"/vehicles/{vehicle['id']}"
    assert client.delete(url, headers=auth_headers).status_code == 204
    assert client.get(url, headers=auth_headers).status_code == 404


def test_decode_vin_endpoint(client: TestClient, auth_headers: dict) -> None:
    resp = client.get(f"/vehicles/decode/{VALID_VIN}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == {
        "vin": VALID_VIN,
        "make": "Honda",
        "model": "Accord",
        "year": 2003,
        "body_type": "Sedan/Saloon",
    }


def test_decode_unknown_vin(client: TestClient, auth_headers: dict) -> None:
    resp = client.get("/vehicles/decode/ABCDEFGHJ12345678", headers=auth_headers)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "invalid_vin"


def test_decode_requires_auth(client: TestClient) -> None:
    assert client.get(f"/vehicles/decode/{VALID_VIN}").status_code == 401


def test_decode_upstream_timeout_returns_504(client: TestClient, auth_headers: dict) -> None:
    class TimeoutDecoder:
        def decode(self, vin: str) -> None:
            raise ExternalServiceTimeoutError("VIN decoding service timed out")

    app.dependency_overrides[get_vin_decoder] = lambda: TimeoutDecoder()
    resp = client.get(f"/vehicles/decode/{VALID_VIN}", headers=auth_headers)
    assert resp.status_code == 504
    assert resp.json()["error"]["code"] == "external_service_timeout"
