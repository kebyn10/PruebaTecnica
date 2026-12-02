"""
Define los endpoints HTTP para el ciclo de vida de llamadas privadas (`/calls`).

Separa la capa de transporte HTTP (validación de entrada, protección CSRF,
autenticación y traducción de excepciones de dominio a códigos HTTP) de la
lógica transaccional y multimedia implementada en `call_service`.
"""

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response
)
import uuid

from sqlalchemy.orm import Session
from app.services.livekit_service import LiveKitServiceError
from app.core.database import get_db

from app.core.dependencies import (
    get_current_user,
    require_trusted_origin
)

from app.models.user import User

from app.schemas.call import (
    CallCreate,
    CallResponse,
    CallContactResponse,
    CallTokenResponse
)

from app.services.call_service import (
    create_call,
    get_incoming_calls,
    list_calls,
    list_call_contacts,
    get_call_by_id,
    accept_call,
    reject_call,
    cancel_call,
    create_call_token,
    sync_call,
    end_call,
    CallParticipantNotFoundError,
    InvalidCallError,
    UserBusyError,
    CallNotFoundError,
    CallPermissionError,
    InvalidCallStateError
)


router = APIRouter(
    prefix="/calls",
    tags=["Calls"]
)


@router.post(
    "",
    response_model=CallResponse,
    status_code=201,
    dependencies=[Depends(require_trusted_origin)]
)
def create(
    data: CallCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Inicia una nueva llamada entre portería (admin) y un residente (user).

    Requiere usuario autenticado y origen confiable (CSRF).

    Args:
        data: Cuerpo con el `receiver_id` destinatario.
        current_user: Usuario autenticado que origina la llamada.
        db: Sesión de base de datos.

    Returns:
        CallResponse: Llamada creada en estado `ringing` (HTTP 201).

    Raises:
        HTTPException: 400 si es autollamada o mismo rol; 401 si no hay sesión;
            403 si falla CSRF; 404 si el participante no existe o está inactivo;
            409 si alguno de los participantes está ocupado.
    """

    try:
        return create_call(
            db,
            current_user,
            data.receiver_id
        )

    except CallParticipantNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Participant unavailable."
        )

    except InvalidCallError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except UserBusyError:
        raise HTTPException(
            status_code=409,
            detail="One of the participants is busy."
        )


@router.get(
    "/incoming",
    response_model=list[CallResponse]
)
def incoming(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lista las llamadas entrantes vigentes (`ringing`) dirigidas al usuario.

    Args:
        current_user: Usuario autenticado receptor.
        db: Sesión de base de datos.

    Returns:
        list[CallResponse]: Llamadas entrantes ordenadas por fecha descendente.
    """

    return get_incoming_calls(db, current_user)


@router.get(
    "/contacts",
    response_model=list[CallContactResponse]
)
def contacts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lista los contactos activos disponibles para llamar según el rol contrario.

    Args:
        current_user: Usuario autenticado.
        db: Sesión de base de datos.

    Returns:
        list[CallContactResponse]: Contactos activos (sin exponer correos).
    """

    return list_call_contacts(db, current_user)


@router.get(
    "",
    response_model=list[CallResponse]
)
def history(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retorna el historial paginado de llamadas donde participa el usuario.

    Args:
        offset: Desplazamiento inicial (>= 0).
        limit: Cantidad máxima de registros (1 a 100).
        current_user: Usuario autenticado.
        db: Sesión de base de datos.

    Returns:
        list[CallResponse]: Historial de llamadas del usuario.
    """

    return list_calls(
        db,
        current_user,
        offset,
        limit
    )




def execute_call_action(
    action,
    db: Session,
    call_id: uuid.UUID,
    current_user: User
) -> CallResponse:
    """Centraliza la ejecución y el manejo de excepciones de acciones sobre llamadas.

    Garantiza `db.rollback()` ante errores de dominio (`CallNotFoundError`,
    `CallPermissionError`, `InvalidCallStateError`) para liberar bloqueos de
    fila y traduce cada excepción a su código HTTP (404, 403 o 409).

    Args:
        action: Función de `call_service` con firma `(db, call_id, current_user)`.
        db: Sesión de base de datos.
        call_id: UUID de la llamada objetivo.
        current_user: Usuario autenticado que solicita la acción.

    Returns:
        CallResponse: Representación serializada de la llamada resultante.

    Raises:
        HTTPException: 404 si no existe o no es participante; 403 si no tiene
            permiso sobre la acción; 409 si el estado actual no permite la transición.
    """

    try:
        return CallResponse.model_validate(
            action(db, call_id, current_user)
        )

    except CallNotFoundError:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Call not found."
        )

    except CallPermissionError as error:
        db.rollback()

        raise HTTPException(
            status_code=403,
            detail=str(error)
        )

    except InvalidCallStateError as error:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )



@router.post(
    "/{call_id}/accept",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def accept(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Acepta una llamada entrante (`ringing` -> `connecting`) creando la sala LiveKit.

    Solo puede ejecutarlo el receptor (`receiver_id`). Requiere origen confiable.

    Raises:
        HTTPException: 403 (sin permiso o CSRF), 404 (no encontrada), 409 (estado inválido),
            503 si LiveKit falla al crear la sala.
    """

    try:
        return execute_call_action(
            accept_call,
            db,
            call_id,
            current_user
        )

    except LiveKitServiceError:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Unable to create LiveKit room."
        )
    
@router.post(
    "/{call_id}/reject",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def reject(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Rechaza una llamada entrante (`ringing` -> `rejected`). Solo para el receptor."""

    return execute_call_action(
        reject_call,
        db,
        call_id,
        current_user
    )



@router.post(
    "/{call_id}/cancel",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def cancel(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cancela una llamada saliente que aún suena (`ringing` -> `canceled`). Solo para el emisor."""

    return execute_call_action(
        cancel_call,
        db,
        call_id,
        current_user
    )



@router.get(
    "/{call_id}",
    response_model=CallResponse
)
def get_by_id(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Obtiene el estado actual de una llamada si el usuario es participante."""

    return execute_call_action(
        get_call_by_id,
        db,
        call_id,
        current_user
    )





@router.post(
    "/{call_id}/token",
    response_model=CallTokenResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def token(
    call_id: uuid.UUID,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Emite credenciales efímeras de LiveKit (`server_url` y JWT) para la llamada.

    Solo disponible en estados `connecting` o `in_progress` para participantes
    de la llamada. Incluye `Cache-Control: no-store`.

    Raises:
        HTTPException: 401 (no autenticado), 403 (CSRF), 404 (no encontrada o no participante),
            409 (estado inválido para conectarse).
    """

    try:
        credentials = create_call_token(
            db,
            call_id,
            current_user
        )

        response.headers["Cache-Control"] = "no-store"

        return credentials

    except CallNotFoundError:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Call not found."
        )

    except InvalidCallStateError as error:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

@router.post(
    "/{call_id}/sync",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def sync(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Sincroniza el estado de la llamada consultando participantes activos en LiveKit.

    Permite avanzar de `connecting` a `in_progress` o cerrar llamadas
    abandonadas (`failed` / `completed`) mediante polling del cliente.

    Raises:
        HTTPException: 403 (CSRF), 404 (no encontrada), 503 (LiveKit no disponible).
    """

    try:
        return execute_call_action(
            sync_call,
            db,
            call_id,
            current_user
        )

    except LiveKitServiceError:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="LiveKit service unavailable."
        )   





@router.post(
    "/{call_id}/end",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def end(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Finaliza una llamada activa (`connecting` o `in_progress`) y cierra su sala LiveKit.

    Raises:
        HTTPException: 403 (CSRF), 404 (no encontrada), 409 (estado inválido),
            503 (LiveKit no disponible al cerrar la sala).
    """

    try:
        return execute_call_action(
            end_call,
            db,
            call_id,
            current_user
        )

    except LiveKitServiceError:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Unable to close LiveKit room."
        )