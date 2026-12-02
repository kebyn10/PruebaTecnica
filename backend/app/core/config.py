import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(
    Path(__file__).resolve().parents[2] / ".env"
)

SESSION_COOKIE_NAME = "session_token"

COOKIE_SECURE = (
    os.getenv("COOKIE_SECURE", "true").lower() == "true"
)

ALLOWED_ORIGINS = {
    origin.strip()
    for origin in os.getenv(
        "APP_ALLOWED_ORIGINS", ""
    ).split(",")
    if origin.strip()
}


LIVEKIT_URL = os.environ["LIVEKIT_URL"]

CALL_RING_TIMEOUT_SECONDS = 60


CALL_CONNECTION_DEADLINE_SECONDS = 120