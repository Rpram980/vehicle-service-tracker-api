"""Registration and login business logic."""

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import Token, UserCreate

logger = logging.getLogger(__name__)


class AuthService:
    """Handles account creation and credential checks."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.users = UserRepository(session)

    def register(self, data: UserCreate) -> User:
        """Create a user; raise ``ConflictError`` if the email is taken."""
        if self.users.get_by_email(data.email):
            raise ConflictError("Email is already registered")
        user = User(email=data.email, hashed_password=hash_password(data.password))
        try:
            self.users.add(user)
            self.session.commit()
        except IntegrityError as exc:  # concurrent registration race
            self.session.rollback()
            raise ConflictError("Email is already registered") from exc
        logger.info("Registered user id=%s", user.id)
        return user

    def login(self, email: str, password: str) -> Token:
        """Validate credentials and return a bearer token."""
        user = self.users.get_by_email(email.strip().lower())
        if user is None or not verify_password(password, user.hashed_password):
            logger.warning("Failed login attempt")
            raise UnauthorizedError("Incorrect email or password")
        return Token(access_token=create_access_token(str(user.id)))

    def get_user_from_subject(self, subject: str) -> User:
        """Resolve a token subject to a user or raise ``UnauthorizedError``."""
        user = self.users.get_by_id(int(subject)) if subject.isdigit() else None
        if user is None:
            raise UnauthorizedError("User no longer exists")
        return user
