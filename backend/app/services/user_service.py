"""
Implementa la lógica de negocio para la gestión administrativa de usuarios.

Encapsula la creación con control de unicidad de correo, listado paginado,
consulta individual y actualización parcial con bloqueo pesimista y revocación
automática de sesiones cuando se desactiva un usuario.
"""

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
    """Se lanza al intentar registrar un correo electrónico ya existente."""
    pass


def create_user(
    db: Session,
    data: UserCreate
) -> User:
    """Crea un nuevo usuario activo con su contraseña hasheada mediante Argon2.

    Realiza una comprobación previa de unicidad y mantiene además el manejo de
    `IntegrityError` (SQLSTATE 23505) para cubrir condiciones de carrera entre
    peticiones concurrentes con el mismo correo.

    Args:
        db: Sesión de base de datos.
        data: Datos validados del nuevo usuario.

    Returns:
        User: Usuario recién persistido y refrescado desde PostgreSQL.

    Raises:
        DuplicateEmailError: Si el correo ya está registrado.
    """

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

        # 23505 corresponde a unique_violation en PostgreSQL.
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
    """Lista usuarios ordenados de más reciente a más antiguo con paginación.

    Args:
        db: Sesión de base de datos.
        offset: Número de registros a omitir.
        limit: Cantidad máxima de registros a retornar.

    Returns:
        list[User]: Lista de usuarios encontrados.
    """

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
    """Busca un usuario por su identificador UUID.

    Args:
        db: Sesión de base de datos.
        user_id: UUID del usuario buscado.

    Returns:
        User | None: Instancia del usuario o None si no existe.
    """

    return db.get(User, user_id)





class UserNotFoundError(Exception):
    """Se lanza cuando el usuario objetivo no existe en la base de datos."""
    pass


class AdminDeactivationError(Exception):
    """Se lanza al intentar desactivar una cuenta con rol administrador."""
    pass


def update_user(
    db: Session,
    user_id: uuid.UUID,
    data: UserUpdate
) -> User:
    """Actualiza parcialmente un usuario aplicando bloqueo pesimista de fila.

    Si `is_active` cambia a `False`, revoca en la misma transacción todas las
    sesiones activas del usuario para impedir que continúe autenticándose.

    Args:
        db: Sesión de base de datos.
        user_id: UUID del usuario a modificar.
        data: Campos validados a actualizar (`name` y/o `is_active`).

    Returns:
        User: Usuario actualizado y refrescado desde PostgreSQL.

    Raises:
        UserNotFoundError: Si no existe ningún usuario con `user_id`.
        AdminDeactivationError: Si se intenta desactivar a un usuario `ADMIN`.
    """

    # Bloqueo pesimista para serializar actualizaciones concurrentes sobre el mismo usuario.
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
        # Revoca todas las sesiones vigentes dentro de la misma transacción atómica.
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