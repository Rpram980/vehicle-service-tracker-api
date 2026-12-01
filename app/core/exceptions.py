"""Domain exceptions. Each maps to an HTTP status and a stable machine-readable code."""

from typing import Any


class AppError(Exception):
    """Base class for all expected application errors."""

    status_code: int = 500
    code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        details: Any | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details = details
        self.headers = headers


class NotFoundError(AppError):
    """Requested resource does not exist (or is not visible to the caller)."""

    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    """Request conflicts with existing state, e.g. a duplicate VIN or email."""

    status_code = 409
    code = "conflict"


class UnauthorizedError(AppError):
    """Missing, invalid or expired credentials."""

    status_code = 401
    code = "unauthorized"

    def __init__(self, message: str = "Could not validate credentials", **kwargs: Any) -> None:
        kwargs.setdefault("headers", {"WWW-Authenticate": "Bearer"})
        super().__init__(message, **kwargs)


class BusinessValidationError(AppError):
    """Input is well-formed but violates a business rule."""

    status_code = 422
    code = "validation_error"


class InvalidVINError(BusinessValidationError):
    """The VIN is malformed or could not be decoded."""

    code = "invalid_vin"


class ExternalServiceError(AppError):
    """An upstream dependency (NHTSA) failed or returned garbage."""

    status_code = 502
    code = "external_service_error"


class ExternalServiceTimeoutError(ExternalServiceError):
    """An upstream dependency did not answer in time."""

    status_code = 504
    code = "external_service_timeout"
