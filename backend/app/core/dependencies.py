from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import (
    SESSION_COOKIE_NAME,
    ALLOWED_ORIGINS
)
from app.models.user import User,UserRole
from app.services.auth_service import get_authenticated_user

def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
) -> User:

    token = request.cookies.get(
        SESSION_COOKIE_NAME
    )

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Authentication required."
        )

    user = get_authenticated_user(db, token)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session."
        )

    return user


def require_trusted_origin(request: Request) -> None:

    origin = request.headers.get("origin")

    # print("Received origin:", repr(origin))
    # print("Allowed origins:", ALLOWED_ORIGINS)

    if origin not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Untrusted request origin."
        )



def require_admin(
    current_user: User = Depends(get_current_user)
) -> User:

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=403,
            detail="Administrator privileges required."
        )

    return current_user