"""Service record business logic."""

import logging

from sqlalchemy.orm import Session

from app.core.exceptions import BusinessValidationError, NotFoundError
from app.models.service_record import ServiceRecord
from app.models.user import User
from app.repositories.service_record_repository import ServiceFilters, ServiceRecordRepository
from app.repositories.vehicle_repository import VehicleRepository
from app.schemas.common import Page, Pagination
from app.schemas.service_record import (
    ServiceRecordCreate,
    ServiceRecordRead,
    ServiceRecordUpdate,
    VehicleSummary,
)

logger = logging.getLogger(__name__)


class ServiceRecordService:
    """Manages maintenance records, always checking vehicle ownership first."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.records = ServiceRecordRepository(session)
        self.vehicles = VehicleRepository(session)

    def create(self, user: User, vehicle_id: int, data: ServiceRecordCreate) -> ServiceRecord:
        """Add a record to one of the user's vehicles."""
        self._require_vehicle(user, vehicle_id)
        record = ServiceRecord(vehicle_id=vehicle_id, **data.model_dump())
        self.records.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def list(
        self, user: User, vehicle_id: int, filters: ServiceFilters, page: Pagination
    ) -> Page[ServiceRecordRead]:
        """Return a filtered, paginated list of a vehicle's records."""
        self._require_vehicle(user, vehicle_id)
        if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
            raise BusinessValidationError("date_from must not be after date_to")
        items, total = self.records.list_for_vehicle(vehicle_id, filters, page)
        return Page[ServiceRecordRead](
            items=[ServiceRecordRead.model_validate(r) for r in items],
            total=total,
            limit=page.limit,
            offset=page.offset,
        )

    def update(self, user: User, record_id: int, data: ServiceRecordUpdate) -> ServiceRecord:
        """Apply the provided fields to a record."""
        record = self._get_record(user, record_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            if value is None and field != "notes":
                continue  # required columns cannot be nulled
            setattr(record, field, value)
        self.session.commit()
        self.session.refresh(record)
        return record

    def delete(self, user: User, record_id: int) -> None:
        """Delete a record."""
        record = self._get_record(user, record_id)
        self.records.delete(record)
        self.session.commit()
        logger.info("Deleted service record id=%s", record_id)

    def summary(self, user: User, vehicle_id: int) -> VehicleSummary:
        """Return SQL-aggregated totals for a vehicle."""
        self._require_vehicle(user, vehicle_id)
        stats = self.records.stats_for_vehicle(vehicle_id)
        return VehicleSummary(
            vehicle_id=vehicle_id,
            service_count=stats.count,
            total_cost=stats.total_cost,
            last_service_date=stats.last_service_date,
        )

    def _require_vehicle(self, user: User, vehicle_id: int) -> None:
        """Raise ``NotFoundError`` unless the vehicle belongs to the user."""
        if self.vehicles.get_owned(vehicle_id, user.id) is None:
            raise NotFoundError("Vehicle not found")

    def _get_record(self, user: User, record_id: int) -> ServiceRecord:
        """Return the user's record or raise ``NotFoundError``."""
        record = self.records.get_owned(record_id, user.id)
        if record is None:
            raise NotFoundError("Service record not found")
        return record
