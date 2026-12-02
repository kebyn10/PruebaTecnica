"""
Define los esquemas Pydantic para la creación, consulta y conexión de llamadas.

Separa la representación de llamadas (`CallResponse`, que oculta `room_name`
para evitar exposición innecesaria), la lista de contactos disponibles y las
credenciales efímeras de LiveKit (`CallTokenResponse`).
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.call import CallStatus
from app.models.user import UserRole


class CallCreate(BaseModel):
    """Esquema de entrada para iniciar una llamada en `POST /calls`."""

    model_config = ConfigDict(extra="forbid")

    receiver_id: uuid.UUID


class CallResponse(BaseModel):
    """Esquema de salida con el estado y marcas temporales de una llamada."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID

    caller_id: uuid.UUID

    receiver_id: uuid.UUID

    status: CallStatus

    requested_at: datetime

    started_at: datetime | None

    ended_at: datetime | None

    duration_seconds: int | None


class CallContactResponse(BaseModel):
    """Esquema mínimo de contacto para listar destinatarios válidos sin exponer correos."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID

    name: str

    role: UserRole




class CallTokenResponse(BaseModel):
    """Credenciales temporales para conectarse a la sala WebRTC en LiveKit."""

    server_url: str

    participant_token: str