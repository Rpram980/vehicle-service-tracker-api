"""Service record endpoints."""

from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, PageParams, RecordFilters, RecordSvc
from app.schemas.common import Page
from app.schemas.service_record import (
    ServiceRecordCreate,
    ServiceRecordRead,
    ServiceRecordUpdate,
)

router = APIRouter(tags=["services"])


@router.post(
    "/vehicles/{vehicle_id}/services",
    response_model=ServiceRecordRead,
    status_code=status.HTTP_201_CREATED,
)
def create_service(
    vehicle_id: int, data: ServiceRecordCreate, user: CurrentUser, svc: RecordSvc
) -> ServiceRecordRead:
    """Log a service record for a vehicle."""
    return ServiceRecordRead.model_validate(svc.create(user, vehicle_id, data))


@router.get("/vehicles/{vehicle_id}/services", response_model=Page[ServiceRecordRead])
def list_services(
    vehicle_id: int,
    user: CurrentUser,
    svc: RecordSvc,
    filters: RecordFilters,
    page: PageParams,
) -> Page[ServiceRecordRead]:
    """List service records, newest first, with optional filters."""
    return svc.list(user, vehicle_id, filters, page)


@router.put("/services/{service_id}", response_model=ServiceRecordRead)
def update_service(
    service_id: int, data: ServiceRecordUpdate, user: CurrentUser, svc: RecordSvc
) -> ServiceRecordRead:
    """Update the provided fields of a service record."""
    return ServiceRecordRead.model_validate(svc.update(user, service_id, data))


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(service_id: int, user: CurrentUser, svc: RecordSvc) -> Response:
    """Delete a service record."""
    svc.delete(user, service_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
