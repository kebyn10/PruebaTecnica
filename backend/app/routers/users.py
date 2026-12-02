import uuid

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query
)

from sqlalchemy.orm import Session

from app.core.database import get_db

from app.core.dependencies import (
    require_admin,
    require_trusted_origin
)

from app.schemas.user import UserCreate, UserResponse

from app.services.user_service import (
    create_user,
    list_users,
    get_user_by_id,
    DuplicateEmailError
)


router = APIRouter(
    prefix="/users",
    tags=["Users"],
    dependencies=[Depends(require_admin)]
)


@router.post(
    "",
    response_model=UserResponse,
    status_code=201,
    dependencies=[Depends(require_trusted_origin)]
)
def create(
    data: UserCreate,
    db: Session = Depends(get_db)
):

    try:
        return create_user(db, data)

    except DuplicateEmailError:
        raise HTTPException(
            status_code=409,
            detail="A user with this email already exists."
        )


@router.get(
    "",
    response_model=list[UserResponse]
)
def get_all(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db)
):

    return list_users(db, offset, limit)


@router.get(
    "/{user_id}",
    response_model=UserResponse
)
def get_by_id(
    user_id: uuid.UUID,
    db: Session = Depends(get_db)
):

    user = get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found."
        )

    return user