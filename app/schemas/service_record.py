"""Service record schemas."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ServiceRecordBase(BaseModel):
    """Fields shared by create and update payloads."""

    service_type: str | None = Field(default=None, min_length=1, max_length=100)
    service_date: date | None = None
    odometer_km: int | None = Field(default=None, ge=0, le=10_000_000)
    cost: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("service_type")
    @classmethod
    def strip_type(cls, value: str | None) -> str | None:
        """Trim whitespace and reject blank types."""
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("service_type must not be blank")
        return value


class ServiceRecordCreate(ServiceRecordBase):
    """Create payload: every core field is mandatory."""

    service_type: str = Field(min_length=1, max_length=100)
    service_date: date
    odometer_km: int = Field(ge=0, le=10_000_000)
    cost: Decimal = Field(ge=0, max_digits=10, decimal_places=2)


class ServiceRecordUpdate(ServiceRecordBase):
    """Update payload: only the provided fields are changed."""


class ServiceRecordRead(BaseModel):
    """Service record as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    service_type: str
    service_date: date
    odometer_km: int
    cost: Decimal
    notes: str | None
    created_at: datetime


class VehicleSummary(BaseModel):
    """Aggregated service statistics for one vehicle."""

    vehicle_id: int
    service_count: int
    total_cost: Decimal
    last_service_date: date | None
