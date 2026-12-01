"""Data access for users."""

from sqlalchemy import select

from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository):
    """Queries and persistence for ``User``."""

    def get_by_id(self, user_id: int) -> User | None:
        """Return the user with this id, if any."""
        return self.session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Return the user with this (lower-cased) email, if any."""
        return self.session.scalar(select(User).where(User.email == email))

    def add(self, user: User) -> User:
        """Stage a new user and flush to obtain its id."""
        self.session.add(user)
        self.session.flush()
        return user
