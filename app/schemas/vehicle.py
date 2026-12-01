"""Vehicle schemas."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.vin import normalize_vin

MAX_YEAR = 2100


def _clean_vin(value: str | None) -> str | None:
    """Normalise an optional VIN (empty string counts as absent)."""
    if value is None or not value.strip():
        return None
    return normalize_vin(value)


class VehicleBase(BaseModel):
    """Fields shared by create and update payloads."""

    vin: str | None = None
    make: str | None = Field(default=None, min_length=1, max_length=100)
    model: str | None = Field(default=None, min_length=1, max_length=100)
    year: int | None = Field(default=None, ge=1886, le=MAX_YEAR)
    body_type: str | None = Field(default=None, max_length=100)

    @field_validator("vin")
    @classmethod
    def validate_vin(cls, value: str | None) -> str | None:
        """Reject malformed VINs and upper-case valid ones."""
        return _clean_vin(value)


class VehicleCreate(VehicleBase):
    """Create payload. Set ``auto_fill_from_vin`` to fill blanks from NHTSA."""

    auto_fill_from_vin: bool = False

    @model_validator(mode="after")
    def check_required(self) -> Self:
        """Require make/model unless they will be decoded from the VIN."""
        if self.auto_fill_from_vin:
            if not self.vin:
                raise ValueError("vin is required when auto_fill_from_vin is true")
        elif not self.make or not self.model:
            raise ValueError("make and model are required unless auto_fill_from_vin is true")
        return self


class VehicleUpdate(VehicleBase):
    """Update payload: only the provided fields are changed."""


class VehicleRead(BaseModel):
    """Vehicle as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    vin: str | None
    make: str
    model: str
    year: int | None
    body_type: str | None
    created_at: datetime
    updated_at: datetime


class VinDecodeResult(BaseModel):
    """Subset of NHTSA vPIC data we expose."""

    vin: str
    make: str
    model: str
    year: int | None
    body_type: str | None
