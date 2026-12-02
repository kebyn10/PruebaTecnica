"""
Define los endpoints HTTP de autenticación y gestión de sesión del usuario.

Delega la lógica de validación y persistencia de sesiones a `auth_service` y
configura las cookies `HttpOnly`, `SameSite=Strict` y cabeceras `Cache-Control`.
"""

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
    """Autentica al usuario con correo y contraseña y emite una cookie de sesión.

    Requiere origen confiable (protección CSRF). Si las credenciales son
    válidas y la cuenta está activa, persiste la sesión en PostgreSQL y envía
    el token opaco en una cookie `HttpOnly`, `SameSite=Strict` con `Cache-Control: no-store`.

    Args:
        data: Credenciales validadas (`email` y `password`).
        response: Objeto de respuesta HTTP para adjuntar cookie y cabeceras.
        db: Sesión de base de datos.

    Returns:
        UserResponse: Datos públicos del usuario autenticado.

    Raises:
        HTTPException: 401 si las credenciales son incorrectas o la cuenta está inactiva;
            403 si falla la validación de `Origin`; 422 si el cuerpo es inválido.
    """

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
    """Revoca la sesión actual en PostgreSQL y elimina la cookie del navegador.

    Requiere origen confiable (`require_trusted_origin`). Es idempotente: si no
    hay cookie presente, igualmente limpia la cookie en la respuesta 204.

    Args:
        request: Petición HTTP con las cookies del cliente.
        db: Sesión de base de datos.

    Returns:
        Response: Respuesta vacía con código HTTP 204.

    Raises:
        HTTPException: 403 si la cabecera `Origin` no está en `ALLOWED_ORIGINS`.
    """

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
    """Retorna el perfil del usuario actualmente autenticado.

    Args:
        response: Objeto de respuesta HTTP para fijar `Cache-Control: no-store`.
        current_user: Usuario autenticado resuelto por `get_current_user`.

    Returns:
        UserResponse: Perfil del usuario autenticado.

    Raises:
        HTTPException: 401 si no hay sesión válida.
    """

    response.headers["Cache-Control"] = "no-store"

    return current_user