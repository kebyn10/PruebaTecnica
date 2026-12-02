import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.call import CallStatus
from app.models.user import UserRole


class CallCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    receiver_id: uuid.UUID


class CallResponse(BaseModel):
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
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID

    name: str

    role: UserRole




class CallTokenResponse(BaseModel):
    server_url: str

    participant_token: str