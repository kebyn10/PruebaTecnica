"""
Carga y expone la configuración global del backend desde variables de entorno.

Centraliza los parámetros de cookies de sesión, orígenes confiables para
protección CSRF, credenciales de conexión a LiveKit y los tiempos límite
de la máquina de estados de llamadas.
"""

import os
from pathlib import Path

from dotenv import load_dotenv


# Carga el archivo .env ubicado en la raíz de backend/ (dos niveles arriba de core/).
load_dotenv(
    Path(__file__).resolve().parents[2] / ".env"
)

SESSION_COOKIE_NAME = "session_token"

# En producción debe permanecer en True para exigir HTTPS en el envío de la cookie.
COOKIE_SECURE = (
    os.getenv("COOKIE_SECURE", "true").lower() == "true"
)

# Conjunto de orígenes permitidos para validar la cabecera Origin en peticiones mutables (CSRF).
ALLOWED_ORIGINS = {
    origin.strip()
    for origin in os.getenv(
        "APP_ALLOWED_ORIGINS", ""
    ).split(",")
    if origin.strip()
}


LIVEKIT_URL = os.environ["LIVEKIT_URL"]

# Tiempo máximo en segundos que una llamada puede permanecer en RINGING antes de pasar a MISSED.
CALL_RING_TIMEOUT_SECONDS = 60


# Tiempo máximo desde requested_at para que ambos participantes se conecten en CONNECTING antes de pasar a FAILED.
CALL_CONNECTION_DEADLINE_SECONDS = 120