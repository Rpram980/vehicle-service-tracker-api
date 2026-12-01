"""Shared schemas: pagination and error envelopes."""

from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


@dataclass(frozen=True)
class Pagination:
    """Limit/offset pagination parameters."""

    limit: int = 20
    offset: int = 0


class Page(BaseModel, Generic[T]):  # noqa: UP046 - explicit Generic keeps Pydantic v2 happy
    """A page of results plus the total number of matching rows."""

    items: list[T]
    total: int
    limit: int
    offset: int


class ErrorBody(BaseModel):
    """Inner error object."""

    code: str
    message: str
    details: Any | None = None


class ErrorResponse(BaseModel):
    """Consistent error envelope returned for every failure."""

    error: ErrorBody
