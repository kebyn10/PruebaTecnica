"""
Encapsula la integración con LiveKit Cloud para comunicación WebRTC de voz.

Responsabilidades:
- Emitir tokens JWT efímeros y restringidos por sala, identidad y fuente de audio.
- Crear y cerrar salas explícitamente mediante la API Twirp de LiveKit.
- Consultar participantes activos para sincronizar la máquina de estados.
- Traducir errores de red, timeout o protocolo a `LiveKitServiceError`.
"""

import os
from datetime import timedelta

from dotenv import load_dotenv
from livekit import api
import asyncio

from aiohttp import ClientError
from livekit.protocol.models import ParticipantInfo

load_dotenv()


def generate_token(identity: str, room_name: str) -> str:
    """Genera un JWT de acceso a LiveKit con privilegios mínimos de solo voz.

    El token usa el UUID del usuario como identidad (sin exponer teléfonos ni
    correos), expira a los 2 minutos y prohíbe crear salas (`room_create=False`),
    administrarlas (`room_admin=False`), publicar datos o usar cámara.

    Args:
        identity: Identificador único del participante (UUID en cadena).
        room_name: Nombre exacto de la sala LiveKit autorizada.

    Returns:
        str: Token JWT firmado con `LIVEKIT_API_KEY` y `LIVEKIT_API_SECRET`.
    """

    token = api.AccessToken(
        os.environ["LIVEKIT_API_KEY"],
        os.environ["LIVEKIT_API_SECRET"]
    )

    token.with_identity(identity)

    # TTL corto para limitar la ventana de uso si el token llegara a filtrarse.
    token.with_ttl(timedelta(minutes=2))

    token.with_grants(
    api.VideoGrants(
        room_join=True,
        room=room_name,
        room_create=False,
        room_admin=False,
        can_publish=True,
        can_subscribe=True,
        can_publish_data=False,
        can_publish_sources=["microphone"]
    )
)

    return token.to_jwt()




class LiveKitServiceError(Exception):
    """Error unificado ante fallos de conexión, timeout o respuesta de LiveKit."""
    pass

async def get_active_participants(
    room_name: str,
    active_only: bool = True
) -> set[str]:
    """Consulta las identidades presentes en una sala de LiveKit.

    Si la sala no existe en LiveKit (`not_found`), devuelve un conjunto vacío
    para que `reconcile_call` pueda interpretar que no hay participantes.

    Args:
        room_name: Nombre de la sala en LiveKit.
        active_only: Si es True, exige estado `ParticipantInfo.ACTIVE` (usado
            en `CONNECTING` para confirmar conexión efectiva). Si es False,
            incluye cualquier estado distinto de `DISCONNECTED` (usado en
            `IN_PROGRESS`).

    Returns:
        set[str]: Conjunto de identidades (UUIDs) detectadas en la sala.

    Raises:
        LiveKitServiceError: Si ocurre un error Twirp distinto de `not_found`,
            un fallo HTTP de `aiohttp` o se supera el timeout de 5 segundos.
    """

    try:
        async with api.LiveKitAPI() as client:

            result = await asyncio.wait_for(
                client.room.list_participants(
                    api.ListParticipantsRequest(
                        room=room_name
                    )
                ),
                timeout=5
            )

            return {
                participant.identity
                for participant in result.participants
                if (
                    participant.state == ParticipantInfo.ACTIVE
                    if active_only
                    else participant.state != ParticipantInfo.DISCONNECTED
                )
            }

    except api.TwirpError as error:

        if error.code == "not_found":
            return set()

        raise LiveKitServiceError(
            "Unable to query LiveKit."
        ) from error

    except (ClientError, TimeoutError) as error:

        raise LiveKitServiceError(
            "Unable to connect to LiveKit."
        ) from error


async def close_room(room_name: str) -> None:
    """Elimina una sala en LiveKit para desconectar participantes e impedir reingresos.

    Eliminar la sala no revoca criptográficamente un JWT ya emitido, pero al
    tener `room_create=False` en los grants, ningún participante puede volver
    a unirse ni recrear la sala tras su eliminación. Es idempotente ante `not_found`.

    Args:
        room_name: Nombre de la sala a cerrar.

    Raises:
        LiveKitServiceError: Si falla la comunicación o supera el timeout de 5 segundos.
    """

    try:
        async with api.LiveKitAPI() as client:

            await asyncio.wait_for(
                client.room.delete_room(
                    api.DeleteRoomRequest(
                        room=room_name
                    )
                ),
                timeout=5
            )

    except api.TwirpError as error:

        if error.code == "not_found":
            return

        raise LiveKitServiceError(
            "Unable to close LiveKit room."
        ) from error

    except (ClientError, TimeoutError) as error:

        raise LiveKitServiceError(
            "Unable to connect to LiveKit."
        ) from error





async def create_room(room_name: str) -> None:
    """Crea explícitamente una sala privada en LiveKit para dos participantes.

    Configura `max_participants=2` para impedir el ingreso de terceros y define
    `empty_timeout=120` y `departure_timeout=20` como respaldo en LiveKit si
    ambos clientes pierden conexión abruptamente.

    Args:
        room_name: Nombre único de la sala (`call-<uuid>`).

    Raises:
        LiveKitServiceError: Si LiveKit rechaza la creación, falla la red o
            expira el timeout de 5 segundos.
    """

    try:
        async with api.LiveKitAPI() as client:

            await asyncio.wait_for(
                client.room.create_room(
                    api.CreateRoomRequest(
                        name=room_name,
                        max_participants=2,
                        empty_timeout=120,
                        departure_timeout=20
                    )
                ),
                timeout=5
            )

    except api.TwirpError as error:

        raise LiveKitServiceError(
            "Unable to create LiveKit room."
        ) from error

    except (ClientError, TimeoutError) as error:

        raise LiveKitServiceError(
            "Unable to connect to LiveKit."
        ) from error