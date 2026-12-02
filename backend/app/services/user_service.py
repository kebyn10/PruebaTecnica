import uuid
from datetime import datetime, timezone
from sqlalchemy import select,update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User,UserRole
from app.models.session import UserSession
from app.schemas.user import UserCreate, UserUpdate


class DuplicateEmailError(Exception):
    pass


def create_user(
    db: Session,
    data: UserCreate
) -> User:

    statement = select(User).where(
        User.email == data.email
    )

    existing_user = db.scalar(statement)

    if existing_user is not None:
        raise DuplicateEmailError()

    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
        is_active=True
    )

    try:
        db.add(user)
        db.commit()

    except IntegrityError as error:
        db.rollback()

        if getattr(error.orig, "sqlstate", None) == "23505":
            raise DuplicateEmailError() from error

        raise

    db.refresh(user)

    return user


def list_users(
    db: Session,
    offset: int = 0,
    limit: int = 100
) -> list[User]:

    statement = (
        select(User)
        .order_by(User.created_at.desc(), User.id)
        .offset(offset)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def get_user_by_id(
    db: Session,
    user_id: uuid.UUID
) -> User | None:

    return db.get(User, user_id)





class UserNotFoundError(Exception):
    pass


class AdminDeactivationError(Exception):
    pass


def update_user(
    db: Session,
    user_id: uuid.UUID,
    data: UserUpdate
) -> User:

    statement = (
        select(User)
        .where(User.id == user_id)
        .with_for_update()
    )

    user = db.scalar(statement)

    if user is None:
        raise UserNotFoundError()

    if (
        user.role == UserRole.ADMIN
        and data.is_active is False
    ):
        raise AdminDeactivationError()

    changes = data.model_dump(exclude_unset=True)

    for field, value in changes.items():
        setattr(user, field, value)

    if data.is_active is False:

        statement = (
            update(UserSession)
            .where(
                UserSession.user_id == user.id,
                UserSession.revoked_at.is_(None)
            )
            .values(
                revoked_at=datetime.now(timezone.utc)
            )
        )

        db.execute(statement)

    try:
        db.commit()

    except Exception:
        db.rollback()
        raise

    db.refresh(user)

    return user