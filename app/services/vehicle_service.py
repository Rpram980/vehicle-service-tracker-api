"""Vehicle business logic."""

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.user import User
from app.models.vehicle import Vehicle
from app.repositories.vehicle_repository import VehicleRepository
from app.schemas.common import Page, Pagination
from app.schemas.vehicle import VehicleCreate, VehicleRead, VehicleUpdate, VinDecodeResult
from app.services.vin_decoder import VinDecoderService

logger = logging.getLogger(__name__)


class VehicleService:
    """CRUD for a user's vehicles plus VIN auto-fill."""

    def __init__(self, session: Session, decoder: VinDecoderService) -> None:
        self.session = session
        self.vehicles = VehicleRepository(session)
        self.decoder = decoder

    def decode_vin(self, vin: str) -> VinDecodeResult:
        """Decode a VIN through NHTSA."""
        return self.decoder.decode(vin)

    def get(self, user: User, vehicle_id: int) -> Vehicle:
        """Return the user's vehicle or raise ``NotFoundError``."""
        vehicle = self.vehicles.get_owned(vehicle_id, user.id)
        if vehicle is None:
            raise NotFoundError("Vehicle not found")
        return vehicle

    def list(self, user: User, page: Pagination) -> Page[VehicleRead]:
        """Return one page of the user's vehicles."""
        items, total = self.vehicles.list_owned(user.id, page)
        return Page[VehicleRead](
            items=[VehicleRead.model_validate(v) for v in items],
            total=total,
            limit=page.limit,
            offset=page.offset,
        )

    def create(self, user: User, data: VehicleCreate) -> Vehicle:
        """Create a vehicle, optionally filling blanks from the decoded VIN."""
        self._ensure_vin_free(data.vin)
        values = data.model_dump(exclude={"auto_fill_from_vin"})
        if data.auto_fill_from_vin and data.vin:
            decoded = self.decoder.decode(data.vin)
            for field in ("make", "model", "year", "body_type"):
                if values.get(field) is None:
                    values[field] = getattr(decoded, field)
        vehicle = Vehicle(owner_id=user.id, **values)
        return self._persist(vehicle)

    def update(self, user: User, vehicle_id: int, data: VehicleUpdate) -> Vehicle:
        """Apply the provided fields to a vehicle."""
        vehicle = self.get(user, vehicle_id)
        changes = data.model_dump(exclude_unset=True)
        for required in ("make", "model"):
            if required in changes and changes[required] is None:
                changes.pop(required)
        if changes.get("vin") and changes["vin"] != vehicle.vin:
            self._ensure_vin_free(changes["vin"])
        for field, value in changes.items():
            setattr(vehicle, field, value)
        return self._persist(vehicle)

    def delete(self, user: User, vehicle_id: int) -> None:
        """Delete a vehicle and its records."""
        vehicle = self.get(user, vehicle_id)
        self.vehicles.delete(vehicle)
        self.session.commit()
        logger.info("Deleted vehicle id=%s", vehicle_id)

    def _ensure_vin_free(self, vin: str | None) -> None:
        """Raise ``ConflictError`` if another vehicle already uses this VIN."""
        if vin and self.vehicles.get_by_vin(vin):
            raise ConflictError("A vehicle with this VIN already exists")

    def _persist(self, vehicle: Vehicle) -> Vehicle:
        """Flush and commit, translating unique violations into ``ConflictError``."""
        try:
            self.vehicles.add(vehicle)
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise ConflictError("A vehicle with this VIN already exists") from exc
        self.session.refresh(vehicle)
        return vehicle
