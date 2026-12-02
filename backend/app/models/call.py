"""
Define el modelo ORM de llamadas y la enumeración de su máquina de estados.

Representa la tabla `calls` en PostgreSQL junto con sus restricciones de
integridad (`CheckConstraint`) para garantizar consistencia temporal y de
participantes a nivel de base de datos.
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    Uuid,
    Integer,
    CheckConstraint,
    func
)

from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CallStatus(str, Enum):
    """Estados posibles dentro del ciclo de vida de una llamada.

    Estados activos: `RINGING`, `CONNECTING`, `IN_PROGRESS`.
    Estados terminales: `COMPLETED`, `REJECTED`, `CANCELED`, `MISSED`, `FAILED`.
    """

    RINGING = "ringing"
    CONNECTING = "connecting"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"
    CANCELED = "canceled"
    MISSED = "missed"
    FAILED = "failed"


class Call(Base):
    """Modelo ORM para la tabla `calls`.

    Registra el emisor (`caller_id`), receptor (`receiver_id`), el identificador
    único de sala en LiveKit (`room_name`), el estado actual, las marcas de
    tiempo UTC y la duración calculada en segundos.
    """

    __tablename__ = "calls"

    # Restricciones a nivel de PostgreSQL para reforzar invariantes de negocio
    # incluso ante escrituras fuera del flujo normal de la aplicación.
    __table_args__ = (
        CheckConstraint(
            "caller_id <> receiver_id",
            name="ck_calls_different_participants"
        ),
        CheckConstraint(
            "duration_seconds >= 0",
            name="ck_calls_positive_duration"
        ),
        CheckConstraint(
            "started_at >= requested_at",
            name="ck_calls_valid_start"
        ),
        CheckConstraint(
            "ended_at >= requested_at",
            name="ck_calls_valid_end"
        ),
        CheckConstraint(
            "ended_at >= started_at",
            name="ck_calls_valid_time_range"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    # ondelete="RESTRICT" impide borrar usuarios que tengan historial de llamadas.
    caller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    receiver_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    room_name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    status: Mapped[CallStatus] = mapped_column(
        SQLEnum(
            CallStatus,
            name="call_status",
            values_callable=lambda statuses: [
                status.value for status in statuses
            ]
        ),
        default=CallStatus.RINGING,
        nullable=False
    )

    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    duration_seconds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )