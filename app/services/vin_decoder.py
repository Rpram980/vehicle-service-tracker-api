"""Client for the free NHTSA vPIC VIN decoding API."""

import logging
from typing import Any

import httpx

from app.core.exceptions import (
    ExternalServiceError,
    ExternalServiceTimeoutError,
    InvalidVINError,
)
from app.core.vin import normalize_vin
from app.schemas.vehicle import VinDecodeResult

logger = logging.getLogger(__name__)


class VinDecoderService:
    """Decodes VINs via NHTSA with a hard timeout and defensive parsing."""

    def __init__(
        self,
        base_url: str,
        timeout: float,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._transport = transport

    def decode(self, vin: str) -> VinDecodeResult:
        """Return make/model/year/body type for ``vin`` or raise a domain error."""
        try:
            clean_vin = normalize_vin(vin)
        except ValueError as exc:
            raise InvalidVINError(str(exc)) from exc

        row = self._fetch(clean_vin)
        make = (row.get("Make") or "").strip()
        model = (row.get("Model") or "").strip()
        if not make or not model:
            raise InvalidVINError("NHTSA could not decode this VIN", details=row.get("ErrorText"))

        return VinDecodeResult(
            vin=clean_vin,
            make=make.title(),
            model=model,
            year=self._parse_year(row.get("ModelYear")),
            body_type=(row.get("BodyClass") or "").strip() or None,
        )

    def _fetch(self, vin: str) -> dict[str, Any]:
        """Call NHTSA and return the first result row."""
        url = f"{self.base_url}/DecodeVinValues/{vin}"
        try:
            with httpx.Client(timeout=self.timeout, transport=self._transport) as client:
                response = client.get(url, params={"format": "json"})
                response.raise_for_status()
                payload = response.json()
        except httpx.TimeoutException as exc:
            logger.error("NHTSA request timed out for VIN %s", vin)
            raise ExternalServiceTimeoutError("VIN decoding service timed out") from exc
        except httpx.HTTPError as exc:
            logger.error("NHTSA request failed: %s", exc)
            raise ExternalServiceError("VIN decoding service is unavailable") from exc
        except ValueError as exc:  # response body was not JSON
            logger.error("NHTSA returned invalid JSON")
            raise ExternalServiceError("VIN decoding service returned an invalid response") from exc

        results = payload.get("Results") if isinstance(payload, dict) else None
        if not isinstance(results, list) or not results or not isinstance(results[0], dict):
            raise ExternalServiceError("VIN decoding service returned an unexpected response")
        return results[0]

    @staticmethod
    def _parse_year(raw: Any) -> int | None:
        """Convert NHTSA's string model year to an int when possible."""
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None
