import os
from datetime import timedelta

from dotenv import load_dotenv
from livekit import api

load_dotenv()


def generate_token(identity: str, room_name: str) -> str:

    token = api.AccessToken(
        os.environ["LIVEKIT_API_KEY"],
        os.environ["LIVEKIT_API_SECRET"]
    )

    token.with_identity(identity)

    token.with_ttl(timedelta(minutes=10))

    token.with_grants(
        api.VideoGrants(
            room_join=True,
            room=room_name,
            can_publish=True,
            can_subscribe=True,
            can_publish_data=False,
            can_publish_sources=["microphone"]
        )
    )

    return token.to_jwt()