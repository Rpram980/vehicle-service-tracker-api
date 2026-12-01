"""FastAPI dependencies: sessions, current user, service factories."""

from datetime import date
from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.repositories.service_record_repository import ServiceFilters
from app.schemas.common import Pagination
from app.services.auth_service import AuthService
from app.services.service_record_service import ServiceRecordService
from app.services.vehicle_service import VehicleService
from app.services.vin_decoder import VinDecoderService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_vin_decoder() -> VinDecoderService:
    """Build the NHTSA client from settings (overridden in tests)."""
    settings = get_settings()
    return VinDecoderService(settings.nhtsa_base_url, settings.nhtsa_timeout_seconds)


def get_auth_service(db: DbSession) -> AuthService:
    """Provide an ``AuthService`` bound to the request session."""
    return AuthService(db)


def get_vehicle_service(
    db: DbSession, decoder: Annotated[VinDecoderService, Depends(get_vin_decoder)]
) -> VehicleService:
    """Provide a ``VehicleService`` bound to the request session."""
    return VehicleService(db, decoder)


def get_record_service(db: DbSession) -> ServiceRecordService:
    """Provide a ``ServiceRecordService`` bound to the request session."""
    return ServiceRecordService(db)


def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Resolve the bearer token to a user, or raise 401."""
    if not token:
        raise UnauthorizedError("Not authenticated")
    return auth.get_user_from_subject(decode_access_token(token))


def get_pagination(
    limit: Annotated[int, Query(ge=1, le=100, description="Page size")] = 20,
    offset: Annotated[int, Query(ge=0, description="Rows to skip")] = 0,
) -> Pagination:
    """Parse limit/offset query parameters."""
    return Pagination(limit=limit, offset=offset)


def get_service_filters(
    service_type: Annotated[str | None, Query(description="Exact type, case-insensitive")] = None,
    date_from: Annotated[date | None, Query(description="Inclusive start date")] = None,
    date_to: Annotated[date | None, Query(description="Inclusive end date")] = None,
) -> ServiceFilters:
    """Parse service-record filter query parameters."""
    return ServiceFilters(service_type=service_type, date_from=date_from, date_to=date_to)


CurrentUser = Annotated[User, Depends(get_current_user)]
AuthSvc = Annotated[AuthService, Depends(get_auth_service)]
VehicleSvc = Annotated[VehicleService, Depends(get_vehicle_service)]
RecordSvc = Annotated[ServiceRecordService, Depends(get_record_service)]
PageParams = Annotated[Pagination, Depends(get_pagination)]
RecordFilters = Annotated[ServiceFilters, Depends(get_service_filters)]
