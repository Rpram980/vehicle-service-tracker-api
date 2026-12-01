"""Service record tests: CRUD, validation, filtering, summary, permissions."""

from fastapi.testclient import TestClient


def _add(client: TestClient, headers: dict, vehicle_id: int, **overrides) -> dict:
    payload = {
        "service_type": "Oil change",
        "service_date": "2025-01-15",
        "odometer_km": 10000,
        "cost": "49.99",
        "notes": "Synthetic 5W-30",
    } | overrides
    resp = client.post(f"/vehicles/{vehicle_id}/services", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_create_service_record(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    record = _add(client, auth_headers, vehicle["id"])
    assert record["vehicle_id"] == vehicle["id"]
    assert record["cost"] == "49.99"
    assert record["service_type"] == "Oil change"


def test_negative_cost_rejected(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    resp = client.post(
        f"/vehicles/{vehicle['id']}/services",
        json={"service_type": "Tyres", "service_date": "2025-01-01", "odometer_km": 1, "cost": -5},
        headers=auth_headers,
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["details"][0]["field"] == "cost"


def test_negative_odometer_rejected(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    resp = client.post(
        f"/vehicles/{vehicle['id']}/services",
        json={"service_type": "Tyres", "service_date": "2025-01-01", "odometer_km": -1, "cost": 5},
        headers=auth_headers,
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["details"][0]["field"] == "odometer_km"


def test_missing_fields_and_bad_date_rejected(
    client: TestClient, vehicle: dict, auth_headers: dict
) -> None:
    resp = client.post(
        f"/vehicles/{vehicle['id']}/services",
        json={"service_type": "Tyres", "service_date": "not-a-date"},
        headers=auth_headers,
    )
    assert resp.status_code == 422
    fields = {d["field"] for d in resp.json()["error"]["details"]}
    assert {"service_date", "odometer_km", "cost"} <= fields


def test_list_filter_and_paginate(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    vid = vehicle["id"]
    _add(client, auth_headers, vid, service_type="Oil change", service_date="2025-01-10")
    _add(client, auth_headers, vid, service_type="Brakes", service_date="2025-03-05", cost="200")
    _add(client, auth_headers, vid, service_type="oil change", service_date="2025-06-20")

    everything = client.get(f"/vehicles/{vid}/services", headers=auth_headers).json()
    assert everything["total"] == 3
    assert [r["service_date"] for r in everything["items"]] == [
        "2025-06-20",
        "2025-03-05",
        "2025-01-10",
    ]  # newest first

    oil = client.get(f"/vehicles/{vid}/services?service_type=OIL CHANGE", headers=auth_headers)
    assert oil.json()["total"] == 2

    ranged = client.get(
        f"/vehicles/{vid}/services?date_from=2025-02-01&date_to=2025-04-01", headers=auth_headers
    )
    assert [r["service_type"] for r in ranged.json()["items"]] == ["Brakes"]

    paged = client.get(f"/vehicles/{vid}/services?limit=1&offset=1", headers=auth_headers).json()
    assert paged["total"] == 3 and len(paged["items"]) == 1
    assert paged["items"][0]["service_date"] == "2025-03-05"


def test_invalid_date_range_rejected(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    resp = client.get(
        f"/vehicles/{vehicle['id']}/services?date_from=2025-05-01&date_to=2025-01-01",
        headers=auth_headers,
    )
    assert resp.status_code == 422


def test_pagination_bounds_validated(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    resp = client.get(f"/vehicles/{vehicle['id']}/services?limit=0", headers=auth_headers)
    assert resp.status_code == 422


def test_update_service_record(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    record = _add(client, auth_headers, vehicle["id"])
    resp = client.put(
        f"/services/{record['id']}", json={"cost": "75.50", "notes": None}, headers=auth_headers
    )
    assert resp.status_code == 200
    assert resp.json()["cost"] == "75.50"
    assert resp.json()["notes"] is None
    assert resp.json()["service_type"] == "Oil change"


def test_update_rejects_negative_cost(
    client: TestClient, vehicle: dict, auth_headers: dict
) -> None:
    record = _add(client, auth_headers, vehicle["id"])
    resp = client.put(f"/services/{record['id']}", json={"cost": "-1"}, headers=auth_headers)
    assert resp.status_code == 422


def test_delete_service_record(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    record = _add(client, auth_headers, vehicle["id"])
    assert client.delete(f"/services/{record['id']}", headers=auth_headers).status_code == 204
    assert client.delete(f"/services/{record['id']}", headers=auth_headers).status_code == 404


def test_other_user_cannot_touch_records(
    client: TestClient, vehicle: dict, auth_headers: dict, other_headers: dict
) -> None:
    record = _add(client, auth_headers, vehicle["id"])
    vid = vehicle["id"]
    assert client.get(f"/vehicles/{vid}/services", headers=other_headers).status_code == 404
    assert client.get(f"/vehicles/{vid}/summary", headers=other_headers).status_code == 404
    assert (
        client.put(f"/services/{record['id']}", json={"cost": 1}, headers=other_headers).status_code
        == 404
    )
    assert client.delete(f"/services/{record['id']}", headers=other_headers).status_code == 404
    body = {"service_type": "x", "service_date": "2025-01-01", "odometer_km": 1, "cost": 1}
    assert (
        client.post(f"/vehicles/{vid}/services", json=body, headers=other_headers).status_code
        == 404
    )


def test_summary_aggregates(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    vid = vehicle["id"]
    _add(client, auth_headers, vid, cost="49.99", service_date="2025-01-10")
    _add(client, auth_headers, vid, cost="200.01", service_date="2025-08-30")
    _add(client, auth_headers, vid, cost="50.00", service_date="2025-04-02")
    resp = client.get(f"/vehicles/{vid}/summary", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == {
        "vehicle_id": vid,
        "service_count": 3,
        "total_cost": "300.00",
        "last_service_date": "2025-08-30",
    }


def test_summary_empty_vehicle(client: TestClient, vehicle: dict, auth_headers: dict) -> None:
    resp = client.get(f"/vehicles/{vehicle['id']}/summary", headers=auth_headers)
    assert resp.json() == {
        "vehicle_id": vehicle["id"],
        "service_count": 0,
        "total_cost": "0.00",
        "last_service_date": None,
    }


def test_deleting_vehicle_removes_its_records(
    client: TestClient, vehicle: dict, auth_headers: dict
) -> None:
    record = _add(client, auth_headers, vehicle["id"])
    assert client.delete(f"/vehicles/{vehicle['id']}", headers=auth_headers).status_code == 204
    assert (
        client.put(f"/services/{record['id']}", json={"cost": 1}, headers=auth_headers).status_code
        == 404
    )
