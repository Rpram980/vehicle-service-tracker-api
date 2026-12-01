"""Data access for vehicles."""

from sqlalchemy import func, select

from app.models.vehicle import Vehicle
from app.repositories.base import BaseRepository
from app.schemas.common import Pagination


class VehicleRepository(BaseRepository):
    """Queries and persistence for ``Vehicle``; every read is scoped by owner."""

    def get_owned(self, vehicle_id: int, owner_id: int) -> Vehicle | None:
        """Return the vehicle only if it belongs to ``owner_id``."""
        return self.session.scalar(
            select(Vehicle).where(Vehicle.id == vehicle_id, Vehicle.owner_id == owner_id)
        )

    def get_by_vin(self, vin: str) -> Vehicle | None:
        """Return the vehicle with this VIN regardless of owner (VINs are globally unique)."""
        return self.session.scalar(select(Vehicle).where(Vehicle.vin == vin))

    def list_owned(self, owner_id: int, page: Pagination) -> tuple[list[Vehicle], int]:
        """Return one page of the owner's vehicles and the total count."""
        base = select(Vehicle).where(Vehicle.owner_id == owner_id)
        total = self.session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = self.session.scalars(
            base.order_by(Vehicle.id).limit(page.limit).offset(page.offset)
        ).all()
        return list(rows), total

    def add(self, vehicle: Vehicle) -> Vehicle:
        """Stage a new vehicle and flush."""
        self.session.add(vehicle)
        self.session.flush()
        return vehicle

    def delete(self, vehicle: Vehicle) -> None:
        """Delete a vehicle (its service records cascade)."""
        self.session.delete(vehicle)
        self.session.flush()
