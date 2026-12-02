"""
Define el modelo ORM de usuarios y la enumeración de roles del sistema.

Representa la tabla `users` en PostgreSQL, donde se almacenan las cuentas
de portería/administración (`admin`) y residentes (`user`), sus credenciales
hasheadas con Argon2 y su estado de activación.
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import String, Boolean, DateTime, func
from sqlalchemy import Enum as SQLEnum
from sqlalchemy import Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class UserRole(str, Enum):
    """Roles disponibles para control de acceso (RBAC) y reglas de llamada."""

    ADMIN = "admin"
    USER = "user"


class User(Base):
    """Modelo ORM para la tabla `users`.

    Almacena la identidad única (UUID), datos de perfil, rol y estado de
    habilitación de cada usuario del edificio residencial.
    """

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(254),
        unique=True,
        nullable=False
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    # values_callable asegura que PostgreSQL persista los valores en minúscula ("admin", "user").
    role: Mapped[UserRole] = mapped_column(
        SQLEnum(
            UserRole,
            name="user_role",
            values_callable=lambda roles: [
                role.value for role in roles
            ]
        ),
        default=UserRole.USER,
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )