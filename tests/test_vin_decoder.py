"""Unit tests for the NHTSA client using httpx's mock transport (no network)."""

import httpx
import pytest

from app.core.exceptions import ExternalServiceError, ExternalServiceTimeoutError, InvalidVINError
from app.services.vin_decoder import VinDecoderService

VIN = "1HGCM82633A004352"


def _decoder(handler) -> VinDecoderService:
    return VinDecoderService(
        "https://example.test/api/vehicles", timeout=1.0, transport=httpx.MockTransport(handler)
    )


def _ok(row: dict):
    return lambda request: httpx.Response(200, json={"Results": [row]})


def test_decode_success_and_request_shape() -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return httpx.Response(
            200,
            json={
                "Results": [
                    {"Make": "HONDA", "Model": "Accord", "ModelYear": "2003", "BodyClass": "Sedan"}
                ]
            },
        )

    result = _decoder(handler).decode(VIN.lower())
    assert seen["url"] == f"https://example.test/api/vehicles/DecodeVinValues/{VIN}?format=json"
    assert (result.make, result.model, result.year, result.body_type) == (
        "Honda",
        "Accord",
        2003,
        "Sedan",
    )


def test_decode_handles_missing_year_and_body() -> None:
    result = _decoder(
        _ok({"Make": "Ford", "Model": "Focus", "ModelYear": "", "BodyClass": ""})
    ).decode(VIN)
    assert result.year is None and result.body_type is None


def test_decode_rejects_malformed_vin_without_calling_api() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("API must not be called for a malformed VIN")

    with pytest.raises(InvalidVINError):
        _decoder(handler).decode("123")


def test_decode_undecodable_vin() -> None:
    row = {"Make": "", "Model": "", "ErrorText": "1 - Check digit incorrect"}
    with pytest.raises(InvalidVINError):
        _decoder(_ok(row)).decode(VIN)


def test_decode_timeout_maps_to_504_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(ExternalServiceTimeoutError):
        _decoder(handler).decode(VIN)


def test_decode_connection_error_maps_to_502_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(ExternalServiceError):
        _decoder(handler).decode(VIN)


def test_decode_upstream_500() -> None:
    with pytest.raises(ExternalServiceError):
        _decoder(lambda request: httpx.Response(503)).decode(VIN)


@pytest.mark.parametrize("body", [b"<html>oops</html>", b'{"Results": []}', b'{"nope": 1}'])
def test_decode_garbage_response(body: bytes) -> None:
    with pytest.raises(ExternalServiceError):
        _decoder(lambda request: httpx.Response(200, content=body)).decode(VIN)
