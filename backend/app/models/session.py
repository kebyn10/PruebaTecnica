"""
Define el modelo ORM para las sesiones de usuario persistidas en PostgreSQL.

Permite autenticar peticiones mediante tokens opacos cuyo hash SHA-256 se
almacena en la tabla `sessions`, habilitando expiración y revocación inmediata
en el servidor (por cierre de sesión o desactivación de cuenta).
"""

import uuid
from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class UserSession(Base):
    """Modelo ORM para la tabla `sessions`.

    Registra el ciclo de vida de cada sesión emitida: propietario (`user_id`),
    hash SHA-256 de 64 caracteres hexadecimales (`token_hash`), fecha de
    expiración (`expires_at`) y marca temporal de revocación (`revoked_at`).
    """

    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    # ON DELETE CASCADE elimina automáticamente las sesiones si se borra el usuario.
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )