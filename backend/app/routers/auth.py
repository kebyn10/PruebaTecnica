from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response
)

from sqlalchemy.orm import Session

from app.core.database import get_db

from app.core.config import (
    SESSION_COOKIE_NAME,
    COOKIE_SECURE
)

from app.core.dependencies import (
    get_current_user,
    require_trusted_origin
)

from app.models.user import User

from app.schemas.auth import LoginRequest
from app.schemas.user import UserResponse

from app.services.auth_service import (
    authenticate_user,
    create_session,
    revoke_session,
    SESSION_DURATION_HOURS
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post(
    "/login",
    response_model=UserResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def login(
    data: LoginRequest,
    response: Response,
    db: Session = Depends(get_db)
):

    user = authenticate_user(
        db,
        data.email,
        data.password
    )

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    token = create_session(db, user)

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        max_age=SESSION_DURATION_HOURS * 3600,
        path="/"
    )

    response.headers["Cache-Control"] = "no-store"

    return user


@router.post(
    "/logout",
    status_code=204,
    dependencies=[Depends(require_trusted_origin)]
)
def logout(
    request: Request,
    db: Session = Depends(get_db)
):

    token = request.cookies.get(
        SESSION_COOKIE_NAME
    )

    if token:
        revoke_session(db, token)

    response = Response(status_code=204)

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict"
    )

    return response


@router.get(
    "/me",
    response_model=UserResponse
)
def me(
    response: Response,
    current_user: User = Depends(get_current_user)
):

    response.headers["Cache-Control"] = "no-store"

    return current_user