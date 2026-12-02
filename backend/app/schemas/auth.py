"""
Define los esquemas Pydantic para los flujos de autenticación.

Valida y normaliza el cuerpo de entrada del endpoint de inicio de sesión.
"""

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict,
    field_validator
)


class LoginRequest(BaseModel):
    """Esquema de entrada para `POST /auth/login`.

    Rechaza campos no declarados (`extra="forbid"`) y normaliza el correo
    a minúsculas para comparaciones consistentes con la base de datos.
    """

    model_config = ConfigDict(extra="forbid")

    email: EmailStr

    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Convierte el correo electrónico validado a minúsculas."""
        return value.lower()