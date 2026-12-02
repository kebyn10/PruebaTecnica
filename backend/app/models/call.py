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
    RINGING = "ringing"
    CONNECTING = "connecting"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"
    CANCELED = "canceled"
    MISSED = "missed"
    FAILED = "failed"


class Call(Base):
    __tablename__ = "calls"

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