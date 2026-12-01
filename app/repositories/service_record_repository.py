"""Data access for service records."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select

from app.models.service_record import ServiceRecord
from app.models.vehicle import Vehicle
from app.repositories.base import BaseRepository
from app.schemas.common import Pagination


@dataclass(frozen=True)
class ServiceFilters:
    """Optional filters for listing service records."""

    service_type: str | None = None
    date_from: date | None = None
    date_to: date | None = None


@dataclass(frozen=True)
class ServiceStats:
    """Raw aggregate values for a vehicle's records."""

    count: int
    total_cost: Decimal
    last_service_date: date | None


class ServiceRecordRepository(BaseRepository):
    """Queries and persistence for ``ServiceRecord``."""

    def get_owned(self, record_id: int, owner_id: int) -> ServiceRecord | None:
        """Return the record only if its vehicle belongs to ``owner_id``."""
        return self.session.scalar(
            select(ServiceRecord)
            .join(Vehicle, Vehicle.id == ServiceRecord.vehicle_id)
            .where(ServiceRecord.id == record_id, Vehicle.owner_id == owner_id)
        )

    def list_for_vehicle(
        self, vehicle_id: int, filters: ServiceFilters, page: Pagination
    ) -> tuple[list[ServiceRecord], int]:
        """Return one filtered page (newest first) and the total matching count."""
        stmt = select(ServiceRecord).where(ServiceRecord.vehicle_id == vehicle_id)
        if filters.service_type:
            stmt = stmt.where(
                func.lower(ServiceRecord.service_type) == filters.service_type.strip().lower()
            )
        if filters.date_from:
            stmt = stmt.where(ServiceRecord.service_date >= filters.date_from)
        if filters.date_to:
            stmt = stmt.where(ServiceRecord.service_date <= filters.date_to)

        total = self.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.session.scalars(
            stmt.order_by(ServiceRecord.service_date.desc(), ServiceRecord.id.desc())
            .limit(page.limit)
            .offset(page.offset)
        ).all()
        return list(rows), total

    def stats_for_vehicle(self, vehicle_id: int) -> ServiceStats:
        """Aggregate count, total cost and latest date in a single SQL query."""
        row = self.session.execute(
            select(
                func.count(ServiceRecord.id),
                func.coalesce(func.sum(ServiceRecord.cost), 0),
                func.max(ServiceRecord.service_date),
            ).where(ServiceRecord.vehicle_id == vehicle_id)
        ).one()
        count, total, last = row
        return ServiceStats(
            count=int(count),
            total_cost=Decimal(str(total)).quantize(Decimal("0.01")),
            last_service_date=last,
        )

    def add(self, record: ServiceRecord) -> ServiceRecord:
        """Stage a new record and flush."""
        self.session.add(record)
        self.session.flush()
        return record

    def delete(self, record: ServiceRecord) -> None:
        """Delete a record."""
        self.session.delete(record)
        self.session.flush()
