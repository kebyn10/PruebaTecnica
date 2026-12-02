from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.session import UserSession

from app.core.security import (
    hash_password,
    verify_password,
    generate_session_token,
    hash_session_token
)


SESSION_DURATION_HOURS = 8

DUMMY_PASSWORD_HASH = hash_password(generate_session_token())


def authenticate_user(
    db: Session,
    email: str,
    password: str
) -> User | None:

    statement = select(User).where(
        User.email == email.lower()
    )

    user = db.scalar(statement)

    password_hash = (
        user.password_hash
        if user is not None
        else DUMMY_PASSWORD_HASH
    )

    valid_password = verify_password(
        password,
        password_hash
    )

    if user is None or not valid_password or not user.is_active:
        return None

    return user


def create_session(
    db: Session,
    user: User
) -> str:

    token = generate_session_token()

    now = datetime.now(timezone.utc)

    session = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(token),
        created_at=now,
        expires_at=now + timedelta(
            hours=SESSION_DURATION_HOURS
        )
    )

    db.add(session)
    db.commit()

    return token


def get_authenticated_user(
    db: Session,
    token: str
) -> User | None:

    token_hash = hash_session_token(token)

    now = datetime.now(timezone.utc)

    statement = (
        select(User)
        .join(
            UserSession,
            User.id == UserSession.user_id
        )
        .where(
            UserSession.token_hash == token_hash,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
            User.is_active.is_(True)
        )
    )

    return db.scalar(statement)


def revoke_session(
    db: Session,
    token: str
) -> None:

    statement = (
        update(UserSession)
        .where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.revoked_at.is_(None)
        )
        .values(
            revoked_at=datetime.now(timezone.utc)
        )
    )

    db.execute(statement)
    db.commit()