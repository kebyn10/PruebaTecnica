"""
Orquesta el ciclo de vida, máquina de estados y concurrencia de las llamadas.

Coordina las transiciones persistidas en PostgreSQL con las operaciones de
LiveKit Cloud (`create_room`, `close_room`, `get_active_participants`,
`generate_token`). Utiliza bloqueos pesimistas (`with_for_update()`), orden
determinista de adquisición de bloqueos, refresco de caché ORM
(`populate_existing=True`) y reconciliación bajo demanda (polling/lazy) para
mantener consistencia entre la base de datos y el proveedor multimedia.
"""

import uuid
import asyncio
from datetime import datetime, timezone,timedelta

from sqlalchemy import select, or_,update
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.models.call import Call, CallStatus


from app.core.config import (
    LIVEKIT_URL,
    CALL_RING_TIMEOUT_SECONDS,
    CALL_CONNECTION_DEADLINE_SECONDS
)
from app.services.livekit_service import (
    generate_token,
    get_active_participants,
    close_room,
    create_room
)
ACTIVE_CALL_STATUSES = (
    CallStatus.RINGING,
    CallStatus.CONNECTING,
    CallStatus.IN_PROGRESS
)


class CallParticipantNotFoundError(Exception):
    """Se lanza si el emisor o receptor no existe o está inactivo."""
    pass


class InvalidCallError(Exception):
    """Se lanza cuando la llamada viola reglas de participantes (p. ej. mismo rol o autollamada)."""
    pass


class UserBusyError(Exception):
    """Se lanza cuando alguno de los participantes ya tiene una llamada activa."""
    pass


def create_call(
    db: Session,
    caller: User,
    receiver_id: uuid.UUID
) -> Call:
    """Inicia una nueva solicitud de llamada en estado `RINGING`.

    Flujo transaccional y de concurrencia:
    1. Expira llamadas sin respuesta previas (`expire_unanswered_calls`, hace commit).
    2. Bloquea ambos usuarios en orden determinista por `User.id` (`with_for_update()`)
       para serializar intentos simultáneos de llamada y prevenir deadlocks.
    3. Reconcilia llamadas activas previas de ambos participantes (`reconcile_active_calls`)
       usando `flush()` para no liberar los bloqueos antes de verificar disponibilidad.
    4. Comprueba que ninguno participe en una llamada activa y crea el registro `Call`.

    Args:
        db: Sesión de base de datos.
        caller: Usuario autenticado que origina la llamada.
        receiver_id: UUID del destinatario.

    Returns:
        Call: Registro de llamada creado en estado `RINGING` y refrescado.

    Raises:
        InvalidCallError: Si `caller.id == receiver_id` o ambos tienen el mismo rol.
        CallParticipantNotFoundError: Si algún participante no existe o está inactivo.
        UserBusyError: Si alguno de los dos participantes ya está en una llamada activa.
        LiveKitServiceError: Si falla la consulta a LiveKit durante `reconcile_active_calls`.
    """

    if caller.id == receiver_id:
        raise InvalidCallError(
            "You cannot call yourself."
        )

    participant_ids = [caller.id, receiver_id]

    expire_unanswered_calls(db, participant_ids)

    # Bloqueamos ambos participantes en orden determinista por ID para serializar
    # solicitudes concurrentes y evitar interbloqueos (deadlocks).
    # populate_existing=True fuerza a actualizar la identity map de SQLAlchemy
    # tras el commit previo de expire_unanswered_calls.
    statement = (
        select(User)
        .where(User.id.in_(participant_ids))
        .order_by(User.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    participants = {
        user.id: user
        for user in db.scalars(statement).all()
    }

    caller = participants.get(caller.id)
    receiver = participants.get(receiver_id)

    if (
        caller is None
        or receiver is None
        or not caller.is_active
        or not receiver.is_active
    ):
        raise CallParticipantNotFoundError()

    if caller.role == receiver.role:
        raise InvalidCallError(
        "Calls must be between administrators and residents."
    )

    # Reconcilia llamadas huérfanas o abandonadas antes de evaluar disponibilidad.
    reconcile_active_calls(db, participant_ids)

    busy_statement = (
        select(Call.id)
        .where(
            Call.status.in_(ACTIVE_CALL_STATUSES),
            or_(
                Call.caller_id.in_(participant_ids),
                Call.receiver_id.in_(participant_ids)
            )
        )
        .limit(1)
    )

    if db.scalar(busy_statement) is not None:
        raise UserBusyError()

    call = Call(
        caller_id=caller.id,
        receiver_id=receiver.id,
        room_name=f"call-{uuid.uuid4()}",
        status=CallStatus.RINGING,
        requested_at=datetime.now(timezone.utc)
    )

    db.add(call)
    db.commit()
    db.refresh(call)

    return call

def get_incoming_calls(
    db: Session,
    user: User
) -> list[Call]:
    """Obtiene las llamadas entrantes en estado `RINGING` para el usuario.

    Expira primero las llamadas cuyo tiempo de timbre ya venció para no
    devolver solicitudes caducadas.

    Args:
        db: Sesión de base de datos.
        user: Usuario receptor autenticado.

    Returns:
        list[Call]: Llamadas entrantes vigentes ordenadas de más reciente a más antigua.
    """

    expire_unanswered_calls(db, [user.id])

    statement = (
        select(Call)
        .where(
            Call.receiver_id == user.id,
            Call.status == CallStatus.RINGING
        )
        .order_by(Call.requested_at.desc())
    )

    return list(db.scalars(statement).all())
def list_calls(
    db: Session,
    user: User,
    offset: int = 0,
    limit: int = 100
) -> list[Call]:
    """Lista el historial paginado de llamadas en las que participa el usuario.

    Args:
        db: Sesión de base de datos.
        user: Usuario autenticado (emisor o receptor).
        offset: Desplazamiento para paginación.
        limit: Límite máximo de registros a retornar.

    Returns:
        list[Call]: Llamadas ordenadas por `requested_at` descendente e `id`.
    """

    expire_unanswered_calls(db, [user.id])

    statement = (
        select(Call)
        .where(
            or_(
                Call.caller_id == user.id,
                Call.receiver_id == user.id
            )
        )
        .order_by(Call.requested_at.desc(), Call.id)
        .offset(offset)
        .limit(limit)
    )

    return list(db.scalars(statement).all())

def list_call_contacts(
    db: Session,
    user: User
) -> list[User]:
    """Lista los contactos activos habilitados para comunicarse con el usuario.

    Aplica la regla de comunicación cruzada del edificio: un administrador
    (portería) ve residentes (`USER`) y un residente ve administradores (`ADMIN`).

    Args:
        db: Sesión de base de datos.
        user: Usuario autenticado.

    Returns:
        list[User]: Usuarios activos del rol contrario ordenados alfabéticamente.
    """

    target_role = (
        UserRole.USER
        if user.role == UserRole.ADMIN
        else UserRole.ADMIN
    )

    statement = (
        select(User)
        .where(
            User.role == target_role,
            User.is_active.is_(True)
        )
        .order_by(User.name)
    )

    return list(db.scalars(statement).all())




class CallNotFoundError(Exception):
    """Se lanza cuando la llamada no existe o el usuario no es participante."""
    pass


class CallPermissionError(Exception):
    """Se lanza cuando un participante intenta ejecutar una acción no permitida para su rol en la llamada."""
    pass


class InvalidCallStateError(Exception):
    """Se lanza cuando la transición solicitada no es válida para el estado actual."""
    pass



def get_call_by_id(
    db: Session,
    call_id: uuid.UUID,
    user: User,
    lock: bool = False
) -> Call:
    """Recupera una llamada verificando que el usuario sea participante (prevención IDOR).

    Si el usuario no es `caller_id` ni `receiver_id`, lanza `CallNotFoundError`
    (HTTP 404) para no revelar si el UUID existe en el sistema.

    Args:
        db: Sesión de base de datos.
        call_id: UUID de la llamada.
        user: Usuario autenticado que consulta.
        lock: Si es True, adquiere un bloqueo pesimista (`FOR UPDATE`) y
            refresca la entidad con `populate_existing=True`.

    Returns:
        Call: Instancia de la llamada encontrada.

    Raises:
        CallNotFoundError: Si la llamada no existe o el usuario no participa en ella.
    """

    expire_unanswered_calls(db, [user.id])

    statement = (
        select(Call)
        .where(
            Call.id == call_id,
            or_(
                Call.caller_id == user.id,
                Call.receiver_id == user.id
            )
        )
    )

    if lock:
        statement = (
            statement.with_for_update()
            .execution_options(populate_existing=True)
        )

    call = db.scalar(statement)

    if call is None:
        raise CallNotFoundError()

    return call

def accept_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:
    """Acepta una llamada entrante y crea la sala multimedia en LiveKit.

    La llamada pasa de `RINGING` a `CONNECTING` (no a `IN_PROGRESS`), ya que
    aceptar indica intención de contestar pero la conexión WebRTC efectiva de
    ambos participantes se verifica después mediante `sync_call`.

    Args:
        db: Sesión de base de datos.
        call_id: UUID de la llamada.
        user: Usuario autenticado (debe ser `receiver_id`).

    Returns:
        Call: Llamada actualizada en estado `CONNECTING`.

    Raises:
        CallNotFoundError: Si la llamada no existe o no pertenece al usuario.
        CallPermissionError: Si quien acepta no es el receptor.
        InvalidCallStateError: Si la llamada ya no está en estado `RINGING`.
        LiveKitServiceError: Si falla la creación de la sala en LiveKit.
    """

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.receiver_id != user.id:
        raise CallPermissionError(
            "Only the receiver can accept the call."
        )

    if call.status != CallStatus.RINGING:
        raise InvalidCallStateError(
            "The call is not ringing."
        )

    # Ejecuta la corrutina asíncrona de LiveKit desde el hilo síncrono de FastAPI.
    # Si create_room falla, no se modifica el estado en PostgreSQL.
    asyncio.run(
        create_room(call.room_name)
    )

    call.status = CallStatus.CONNECTING

    db.commit()
    db.refresh(call)

    return call


def reject_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:
    """Rechaza una llamada en estado `RINGING`, llevándola a estado terminal `REJECTED`.

    Args:
        db: Sesión de base de datos.
        call_id: UUID de la llamada.
        user: Usuario autenticado (debe ser `receiver_id`).

    Returns:
        Call: Llamada actualizada en estado `REJECTED` con duración 0.

    Raises:
        CallNotFoundError: Si la llamada no existe o no pertenece al usuario.
        CallPermissionError: Si quien rechaza no es el receptor.
        InvalidCallStateError: Si la llamada no está en estado `RINGING`.
    """

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.receiver_id != user.id:
        raise CallPermissionError(
            "Only the receiver can reject the call."
        )

    if call.status != CallStatus.RINGING:
        raise InvalidCallStateError(
            "The call is not ringing."
        )

    call.status = CallStatus.REJECTED
    call.ended_at = datetime.now(timezone.utc)
    call.duration_seconds = 0

    db.commit()
    db.refresh(call)

    return call



def cancel_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:
    """Cancela una llamada saliente que aún está sonando (`RINGING` -> `CANCELED`).

    Args:
        db: Sesión de base de datos.
        call_id: UUID de la llamada.
        user: Usuario autenticado (debe ser `caller_id`).

    Returns:
        Call: Llamada actualizada en estado `CANCELED` con duración 0.

    Raises:
        CallNotFoundError: Si la llamada no existe o no pertenece al usuario.
        CallPermissionError: Si quien cancela no es el emisor.
        InvalidCallStateError: Si la llamada no está en estado `RINGING`.
    """

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.caller_id != user.id:
        raise CallPermissionError(
            "Only the caller can cancel the call."
        )

    if call.status != CallStatus.RINGING:
        raise InvalidCallStateError(
            "The call is not ringing."
        )

    call.status = CallStatus.CANCELED
    call.ended_at = datetime.now(timezone.utc)
    call.duration_seconds = 0

    db.commit()
    db.refresh(call)

    return call


def create_call_token(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> dict[str, str]:
    """Emite un token JWT efímero de LiveKit para que un participante se una a la sala.

    Solo permite emitir credenciales cuando la llamada está en `CONNECTING` o
    `IN_PROGRESS`. Usa el UUID del usuario como identidad WebRTC.

    Args:
        db: Sesión de base de datos.
        call_id: UUID de la llamada.
        user: Participante autenticado que solicita el token.

    Returns:
        dict[str, str]: Diccionario con `server_url` y `participant_token`.

    Raises:
        CallNotFoundError: Si la llamada no existe o el usuario no participa.
        InvalidCallStateError: Si la llamada no está en `CONNECTING` ni `IN_PROGRESS`.
    """

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.status not in (
        CallStatus.CONNECTING,
        CallStatus.IN_PROGRESS
    ):
        raise InvalidCallStateError(
            "The call is not available for connection."
        )

    token = generate_token(
        identity=str(user.id),
        room_name=call.room_name
    )

    # Libera el bloqueo pesimista adquirido en get_call_by_id.
    db.commit()

    return {
        "server_url": LIVEKIT_URL,
        "participant_token": token
    }

def reconcile_call(call: Call) -> None:
    """Sincroniza en memoria el estado de una llamada activa frente a LiveKit.

    No realiza `commit()` por sí misma; quien la invoca (`sync_call` o
    `reconcile_active_calls`) gestiona el cierre o `flush()` de la transacción.

    Reglas de transición aplicadas:
    - Si está en `CONNECTING`:
      * Si ambos participantes están `ACTIVE` en LiveKit -> pasa a `IN_PROGRESS`
        y registra `started_at`.
      * Si superó `CALL_CONNECTION_DEADLINE_SECONDS` desde `requested_at` -> cierra
        la sala y pasa a `FAILED` con duración 0.
    - Si está en `IN_PROGRESS`:
      * Si falta alguno de los dos participantes en LiveKit -> cierra la sala,
        pasa a `COMPLETED`, registra `ended_at` y calcula `duration_seconds`
        como la diferencia entre el instante de verificación y `started_at`.

    Nota: Al depender de polling (`sync_call`) o reconciliación perezosa, las
    marcas temporales reflejan el momento de verificación del backend y no el
    instante exacto de conexión o desconexión WebRTC.

    Args:
        call: Instancia `Call` bloqueada previamente en la sesión actual.

    Raises:
        LiveKitServiceError: Si falla la consulta o cierre de sala en LiveKit.
    """

    if call.status not in (
        CallStatus.CONNECTING,
        CallStatus.IN_PROGRESS
    ):
        return

    expected_participants = {
        str(call.caller_id),
        str(call.receiver_id)
    }

    # En CONNECTING exige estado ACTIVE; en IN_PROGRESS basta no estar DISCONNECTED.
    participants = asyncio.run(
        get_active_participants(
            call.room_name,
            active_only=(
                call.status == CallStatus.CONNECTING
            )
        )
    )

    now = datetime.now(timezone.utc)

    both_present = expected_participants.issubset(
        participants
    )

    if call.status == CallStatus.CONNECTING:

        if both_present:

            call.status = CallStatus.IN_PROGRESS
            call.started_at = now

        elif (
            now - call.requested_at
        ).total_seconds() >= CALL_CONNECTION_DEADLINE_SECONDS:

            asyncio.run(
                close_room(call.room_name)
            )

            call.status = CallStatus.FAILED
            call.ended_at = datetime.now(timezone.utc)
            call.duration_seconds = 0

    elif call.status == CallStatus.IN_PROGRESS:

        if not both_present:

            asyncio.run(
                close_room(call.room_name)
            )

            now = datetime.now(timezone.utc)

            call.status = CallStatus.COMPLETED
            call.ended_at = now

            call.duration_seconds = max(
                0,
                int(
                    (now - call.started_at).total_seconds()
                )
            )


def sync_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:
    """Sincroniza una llamada activa con LiveKit (usado por polling del cliente).

    Adquiere un bloqueo pesimista sobre la llamada, ejecuta `reconcile_call()`
    y persiste cualquier transición resultante.

    Args:
        db: Sesión de base de datos.
        call_id: UUID de la llamada a sincronizar.
        user: Participante autenticado.

    Returns:
        Call: Llamada actualizada tras consultar LiveKit.

    Raises:
        CallNotFoundError: Si la llamada no existe o el usuario no participa.
        LiveKitServiceError: Si LiveKit no responde durante la verificación.
    """

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    reconcile_call(call)

    db.commit()
    db.refresh(call)

    return call


def end_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:
    """Finaliza explícitamente una llamada en curso o en fase de conexión.

    Cierra primero la sala en LiveKit y luego actualiza PostgreSQL:
    - Si `started_at` existe (estuvo `IN_PROGRESS`), pasa a `COMPLETED` y
      calcula `duration_seconds` hasta el momento actual.
    - Si `started_at` es None (estaba en `CONNECTING` antes de conectarse ambos),
      pasa a `CANCELED` con duración 0.

    Args:
        db: Sesión de base de datos.
        call_id: UUID de la llamada.
        user: Participante autenticado que cuelga.

    Returns:
        Call: Llamada en estado terminal (`COMPLETED` o `CANCELED`).

    Raises:
        CallNotFoundError: Si la llamada no existe o el usuario no participa.
        InvalidCallStateError: Si la llamada no está en `CONNECTING` ni `IN_PROGRESS`.
        LiveKitServiceError: Si falla el cierre de la sala en LiveKit.
    """

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.status not in (
        CallStatus.CONNECTING,
        CallStatus.IN_PROGRESS
    ):
        raise InvalidCallStateError(
            "The call cannot be ended."
        )

    asyncio.run(
        close_room(call.room_name)
    )

    now = datetime.now(timezone.utc)

    call.ended_at = now

    if call.started_at is not None:

        call.duration_seconds = max(
            0,
            int(
                (now - call.started_at).total_seconds()
            )
        )

        call.status = CallStatus.COMPLETED

    else:

        call.duration_seconds = 0
        call.status = CallStatus.CANCELED

    db.commit()
    db.refresh(call)

    return call



def expire_unanswered_calls(
    db: Session,
    participant_ids: list[uuid.UUID]
) -> None:
    """Marca como `MISSED` las llamadas en `RINGING` que superaron el tiempo de espera.

    Se ejecuta de forma perezosa antes de crear o consultar llamadas de los
    participantes indicados. Realiza `commit()` inmediato para que el cambio
    quede visible antes de iniciar bloqueos posteriores.

    Args:
        db: Sesión de base de datos.
        participant_ids: Lista de UUIDs de usuarios cuyas llamadas se evaluarán.
    """

    now = datetime.now(timezone.utc)

    cutoff = now - timedelta(
        seconds=CALL_RING_TIMEOUT_SECONDS
    )

    statement = (
        update(Call)
        .where(
            Call.status == CallStatus.RINGING,
            Call.requested_at <= cutoff,
            or_(
                Call.caller_id.in_(participant_ids),
                Call.receiver_id.in_(participant_ids)
            )
        )
        .values(
            status=CallStatus.MISSED,
            ended_at=now,
            duration_seconds=0
        )
    )

    db.execute(statement)
    db.commit()




def reconcile_active_calls(
    db: Session,
    participant_ids: list[uuid.UUID]
) -> None:
    """Reconcilia llamadas en `CONNECTING` o `IN_PROGRESS` de los participantes.

    Bloquea las filas ordenadas por `Call.id` para evitar deadlocks y ejecuta
    `db.flush()` en lugar de `db.commit()` para mantener abierta la transacción
    (y los bloqueos sobre `users`) iniciada por `create_call`.

    Args:
        db: Sesión de base de datos dentro de una transacción activa.
        participant_ids: UUIDs de los participantes a verificar.

    Raises:
        LiveKitServiceError: Si falla la comunicación con LiveKit al reconciliar.
    """

    statement = (
        select(Call)
        .where(
            Call.status.in_(
                (
                    CallStatus.CONNECTING,
                    CallStatus.IN_PROGRESS
                )
            ),
            or_(
                Call.caller_id.in_(participant_ids),
                Call.receiver_id.in_(participant_ids)
            )
        )
        .order_by(Call.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    calls = db.scalars(statement).all()

    for call in calls:
        reconcile_call(call)

    # flush() envía los UPDATE a PostgreSQL sin cerrar la transacción ni soltar bloqueos.
    db.flush()