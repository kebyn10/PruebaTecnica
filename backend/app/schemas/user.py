"""
Define los esquemas Pydantic para la creación, consulta y actualización de usuarios.

Controla estrictamente los campos aceptados en las peticiones administrativas y
excluye campos sensibles como `password_hash` en las respuestas serializadas.
"""

import uuid
from datetime import datetime

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict,
    field_validator,
    model_validator
)

from app.models.user import UserRole


class UserCreate(BaseModel):
    """Esquema de entrada para crear un usuario mediante `POST /users`."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)

    email: EmailStr

    password: str = Field(min_length=8, max_length=128)

    role: UserRole = UserRole.USER

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        """Elimina espacios en blanco al inicio y final del nombre."""
        if isinstance(value, str):
            return value.strip()

        return value

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Normaliza el correo electrónico a minúsculas."""
        return value.lower()


class UserResponse(BaseModel):
    """Esquema de salida público para representar un usuario sin su hash de contraseña."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID

    name: str

    email: EmailStr

    role: UserRole

    is_active: bool

    created_at: datetime

    updated_at: datetime



class UserUpdate(BaseModel):
    """Esquema de entrada para actualizaciones parciales mediante `PATCH /users/{user_id}`."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    is_active: bool | None = Field(
        default=None,
        strict=True
    )

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        """Elimina espacios en blanco al inicio y final del nombre si es cadena."""
        if isinstance(value, str):
            return value.strip()

        return value

    @model_validator(mode="after")
    def validate_update(self):
        """Exige al menos un campo enviado y prohíbe valores explícitos `null`."""

        if not self.model_fields_set:
            raise ValueError("At least one field is required.")

        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")

        return self