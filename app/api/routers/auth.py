"""Authentication endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import AuthSvc
from app.schemas.user import Token, UserCreate, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, auth: AuthSvc) -> UserRead:
    """Create an account."""
    return UserRead.model_validate(auth.register(data))


@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], auth: AuthSvc) -> Token:
    """Exchange email (as ``username``) and password for a JWT. Form-encoded."""
    return auth.login(form.username, form.password)
