"""
Define los endpoints administrativos para la gestión de usuarios (`/users`).

Todo el router exige el rol `UserRole.ADMIN` mediante la dependencia global
`require_admin`, delegando la lógica de negocio a `user_service`.
"""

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

from app.schemas.user import UserCreate, UserResponse,UserUpdate

from app.services.user_service import (
    create_user,
    list_users,
    get_user_by_id,
    update_user,
    DuplicateEmailError,
    UserNotFoundError,
    AdminDeactivationError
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
    """Crea una nueva cuenta de usuario (residente o administrador).

    Requiere sesión de administrador y cabecera `Origin` confiable.

    Args:
        data: Datos validados del nuevo usuario.
        db: Sesión de base de datos.

    Returns:
        UserResponse: Usuario creado con estado HTTP 201.

    Raises:
        HTTPException: 401 si no está autenticado; 403 si no es admin o falla CSRF;
            409 si el correo ya existe; 422 si la validación de esquema falla.
    """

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
    """Lista los usuarios registrados con paginación por `offset` y `limit`.

    Args:
        offset: Desplazamiento inicial (>= 0).
        limit: Cantidad máxima de resultados (entre 1 y 100).
        db: Sesión de base de datos.

    Returns:
        list[UserResponse]: Lista de usuarios ordenados por fecha de creación.

    Raises:
        HTTPException: 401 si no está autenticado; 403 si no es administrador.
    """

    return list_users(db, offset, limit)


@router.get(
    "/{user_id}",
    response_model=UserResponse
)
def get_by_id(
    user_id: uuid.UUID,
    db: Session = Depends(get_db)
):
    """Obtiene el detalle de un usuario específico por su UUID.

    Args:
        user_id: Identificador UUID del usuario.
        db: Sesión de base de datos.

    Returns:
        UserResponse: Datos públicos del usuario encontrado.

    Raises:
        HTTPException: 401/403 por autenticación o rol; 404 si no existe.
    """

    user = get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found."
        )

    return user




@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def update(
    user_id: uuid.UUID,
    data: UserUpdate,
    db: Session = Depends(get_db)
):
    """Actualiza parcialmente el nombre o estado de activación de un usuario.

    Si se desactiva un residente (`is_active=False`), se revocan sus sesiones
    activas. Impide desactivar cuentas con rol administrador.

    Args:
        user_id: UUID del usuario a modificar.
        data: Campos parciales validados.
        db: Sesión de base de datos.

    Returns:
        UserResponse: Usuario actualizado.

    Raises:
        HTTPException: 401 si no está autenticado; 403 si no es admin, falla CSRF
            o se intenta desactivar a un administrador; 404 si el usuario no existe.
    """

    try:
        return update_user(db, user_id, data)

    except UserNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="User not found."
        )

    except AdminDeactivationError:
        raise HTTPException(
            status_code=403,
            detail="Administrator accounts cannot be deactivated."
        )