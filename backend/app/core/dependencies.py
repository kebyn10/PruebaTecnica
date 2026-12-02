"""
Define las dependencias reutilizables de autenticación, autorización y CSRF.

FastAPI inyecta estas funciones en los routers para validar la cookie de sesión,
verificar el origen de peticiones mutables y restringir rutas administrativas
según el rol del usuario autenticado.
"""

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
    """Obtiene y valida el usuario autenticado a partir de la cookie de sesión.

    Args:
        request: Petición HTTP entrante con las cookies del cliente.
        db: Sesión de base de datos inyectada por FastAPI.

    Returns:
        User: Usuario activo asociado a una sesión vigente y no revocada.

    Raises:
        HTTPException: Con código 401 si falta la cookie o la sesión es inválida,
            expiró, fue revocada o el usuario está inactivo.
    """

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
    """Mitiga ataques CSRF verificando que la cabecera Origin sea confiable.

    Se aplica en endpoints que modifican estado (POST, PATCH). Al exigir que
    `Origin` esté presente en `ALLOWED_ORIGINS`, bloquea peticiones enviadas
    desde sitios de terceros y también peticiones sin cabecera `Origin`.

    Args:
        request: Petición HTTP entrante.

    Raises:
        HTTPException: Con código 403 si el origen falta o no está permitido.
    """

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
    """Restringe el acceso únicamente a usuarios con rol administrador.

    Args:
        current_user: Usuario autenticado resuelto por `get_current_user`.

    Returns:
        User: El mismo usuario autenticado si posee rol `UserRole.ADMIN`.

    Raises:
        HTTPException: Con código 403 si el usuario tiene rol `UserRole.USER`.
    """

    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=403,
            detail="Administrator privileges required."
        )

    return current_user