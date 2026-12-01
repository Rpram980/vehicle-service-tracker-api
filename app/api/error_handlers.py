"""Global exception handlers producing one consistent JSON error shape."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


def _error(
    status_code: int,
    code: str,
    message: str,
    details: Any | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build the standard ``{"error": {...}}`` response."""
    body = {"error": {"code": code, "message": message, "details": details}}
    return JSONResponse(status_code=status_code, content=body, headers=headers)


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    """Handle expected domain errors."""
    return _error(exc.status_code, exc.code, exc.message, exc.details, exc.headers)


async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Flatten Pydantic validation errors into a readable list."""
    details = [
        {
            "field": ".".join(str(p) for p in err["loc"] if p not in ("body", "query", "path")),
            "message": err["msg"],
            "type": err["type"],
        }
        for err in exc.errors()
    ]
    return _error(422, "validation_error", "Request validation failed", details)


async def http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Wrap framework HTTP errors (404 route, 405, ...) in the standard shape."""
    return _error(exc.status_code, "http_error", str(exc.detail), headers=exc.headers)


async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    """Log unexpected errors and return a generic 500 without leaking internals."""
    logger.exception("Unhandled error", exc_info=exc)
    return _error(500, "internal_error", "An unexpected error occurred")


def register_error_handlers(app: FastAPI) -> None:
    """Attach all handlers to the application."""
    app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_error_handler)
