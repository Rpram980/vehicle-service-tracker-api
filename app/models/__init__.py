"""ORM models. Importing this package registers every table on ``Base.metadata``."""

from app.models.service_record import ServiceRecord
from app.models.user import User
from app.models.vehicle import Vehicle

__all__ = ["ServiceRecord", "User", "Vehicle"]
