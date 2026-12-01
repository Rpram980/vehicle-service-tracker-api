"""Base repository."""

from sqlalchemy.orm import Session


class BaseRepository:
    """Holds the session shared by a unit of work. Repositories flush; services commit."""

    def __init__(self, session: Session) -> None:
        self.session = session
