"""FastAPI route dependencies including JWT user authentication."""

from __future__ import annotations

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.core.exceptions import AuthenticationError
from backend.app.core.security import decode_access_token
from backend.app.db.models import User
from backend.app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate the current user from a Bearer JWT token."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing or invalid authorization header.")

    payload = decode_access_token(credentials.credentials)
    user_id = payload["sub"]

    user = db.scalar(
        select(User)
        .options(joinedload(User.profile))
        .where(User.id == user_id)
    )
    if not user or not user.is_active:
        raise AuthenticationError("User account not found or inactive.")
    return user

