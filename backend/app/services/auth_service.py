"""
Gestiona las operaciones de autenticación y el ciclo de vida de las sesiones.

Centraliza la verificación de credenciales contra hashes Argon2 (mitigando
diferencias de tiempo cuando el correo no existe), así como la emisión,
consulta y revocación de sesiones persistidas en PostgreSQL.
"""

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

# Hash auxiliar calculado al cargar el módulo para ejecutar Argon2 incluso
# cuando el correo no existe, reduciendo diferencias de tiempo observables.
DUMMY_PASSWORD_HASH = hash_password(generate_session_token())


def authenticate_user(
    db: Session,
    email: str,
    password: str
) -> User | None:
    """Valida las credenciales de un usuario y verifica que su cuenta esté activa.

    Args:
        db: Sesión de base de datos.
        email: Correo electrónico ingresado (se normaliza a minúsculas).
        password: Contraseña en texto plano a verificar.

    Returns:
        User | None: Instancia del usuario si las credenciales son válidas y la
            cuenta está activa; None en cualquier otro caso.
    """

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
    """Crea una nueva sesión persistida en PostgreSQL y devuelve el token en claro.

    Solo se almacena el hash SHA-256 del token en la tabla `sessions`. El token
    original se retorna una única vez para enviarse en la cookie HttpOnly.
    La expiración es absoluta (8 horas desde la creación, sin renovación deslizante).

    Args:
        db: Sesión de base de datos.
        user: Usuario autenticado propietario de la sesión.

    Returns:
        str: Token opaco aleatorio que debe enviarse al cliente en la cookie.
    """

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
    """Resuelve el usuario autenticado a partir del token de sesión de la cookie.

    Exige simultáneamente que el hash del token exista, la sesión no haya sido
    revocada (`revoked_at IS NULL`), no haya expirado (`expires_at > now`) y
    el usuario continúe activo (`is_active IS TRUE`).

    Args:
        db: Sesión de base de datos.
        token: Token opaco recibido en la cookie de sesión.

    Returns:
        User | None: Usuario válido si la sesión está vigente; None en caso contrario.
    """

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
    """Marca una sesión como revocada en PostgreSQL si aún estaba activa.

    Args:
        db: Sesión de base de datos.
        token: Token opaco de la sesión que se desea invalidar.
    """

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