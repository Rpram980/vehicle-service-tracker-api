"""Vehicle endpoints."""

from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, PageParams, RecordSvc, VehicleSvc
from app.schemas.common import Page
from app.schemas.service_record import VehicleSummary
from app.schemas.vehicle import (
    VehicleCreate,
    VehicleRead,
    VehicleUpdate,
    VinDecodeResult,
)

router = APIRouter(prefix="/vehicles", tags=["vehicles"])


@router.post("", response_model=VehicleRead, status_code=status.HTTP_201_CREATED)
def create_vehicle(data: VehicleCreate, user: CurrentUser, svc: VehicleSvc) -> VehicleRead:
    """Create a vehicle; set ``auto_fill_from_vin`` to fill make/model/year from NHTSA."""
    return VehicleRead.model_validate(svc.create(user, data))


@router.get("", response_model=Page[VehicleRead])
def list_vehicles(user: CurrentUser, svc: VehicleSvc, page: PageParams) -> Page[VehicleRead]:
    """List the current user's vehicles."""
    return svc.list(user, page)


# Declared before ``/{vehicle_id}`` so "decode" is never parsed as an id.
@router.get("/decode/{vin}", response_model=VinDecodeResult)
def decode_vin(vin: str, user: CurrentUser, svc: VehicleSvc) -> VinDecodeResult:  # noqa: ARG001
    """Decode a VIN with the NHTSA vPIC API."""
    return svc.decode_vin(vin)


@router.get("/{vehicle_id}", response_model=VehicleRead)
def get_vehicle(vehicle_id: int, user: CurrentUser, svc: VehicleSvc) -> VehicleRead:
    """Fetch one vehicle."""
    return VehicleRead.model_validate(svc.get(user, vehicle_id))


@router.put("/{vehicle_id}", response_model=VehicleRead)
def update_vehicle(
    vehicle_id: int, data: VehicleUpdate, user: CurrentUser, svc: VehicleSvc
) -> VehicleRead:
    """Update the provided fields of a vehicle."""
    return VehicleRead.model_validate(svc.update(user, vehicle_id, data))


@router.delete("/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle(vehicle_id: int, user: CurrentUser, svc: VehicleSvc) -> Response:
    """Delete a vehicle and all its service records."""
    svc.delete(user, vehicle_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{vehicle_id}/summary", response_model=VehicleSummary)
def vehicle_summary(vehicle_id: int, user: CurrentUser, svc: RecordSvc) -> VehicleSummary:
    """Total cost, last service date and service count (SQL aggregation)."""
    return svc.summary(user, vehicle_id)
