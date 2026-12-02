import os
from datetime import timedelta

from dotenv import load_dotenv
from livekit import api
import asyncio

from aiohttp import ClientError
from livekit.protocol.models import ParticipantInfo

load_dotenv()


def generate_token(identity: str, room_name: str) -> str:

    token = api.AccessToken(
        os.environ["LIVEKIT_API_KEY"],
        os.environ["LIVEKIT_API_SECRET"]
    )

    token.with_identity(identity)

    token.with_ttl(timedelta(minutes=2))

    token.with_grants(
    api.VideoGrants(
        room_join=True,
        room=room_name,
        room_create=False,
        room_admin=False,
        can_publish=True,
        can_subscribe=True,
        can_publish_data=False,
        can_publish_sources=["microphone"]
    )
)

    return token.to_jwt()




class LiveKitServiceError(Exception):
    pass

async def get_active_participants(
    room_name: str,
    active_only: bool = True
) -> set[str]:

    try:
        async with api.LiveKitAPI() as client:

            result = await asyncio.wait_for(
                client.room.list_participants(
                    api.ListParticipantsRequest(
                        room=room_name
                    )
                ),
                timeout=5
            )

            return {
                participant.identity
                for participant in result.participants
                if (
                    participant.state == ParticipantInfo.ACTIVE
                    if active_only
                    else participant.state != ParticipantInfo.DISCONNECTED
                )
            }

    except api.TwirpError as error:

        if error.code == "not_found":
            return set()

        raise LiveKitServiceError(
            "Unable to query LiveKit."
        ) from error

    except (ClientError, TimeoutError) as error:

        raise LiveKitServiceError(
            "Unable to connect to LiveKit."
        ) from error


async def close_room(room_name: str) -> None:

    try:
        async with api.LiveKitAPI() as client:

            await asyncio.wait_for(
                client.room.delete_room(
                    api.DeleteRoomRequest(
                        room=room_name
                    )
                ),
                timeout=5
            )

    except api.TwirpError as error:

        if error.code == "not_found":
            return

        raise LiveKitServiceError(
            "Unable to close LiveKit room."
        ) from error

    except (ClientError, TimeoutError) as error:

        raise LiveKitServiceError(
            "Unable to connect to LiveKit."
        ) from error





async def create_room(room_name: str) -> None:

    try:
        async with api.LiveKitAPI() as client:

            await asyncio.wait_for(
                client.room.create_room(
                    api.CreateRoomRequest(
                        name=room_name,
                        max_participants=2,
                        empty_timeout=120,
                        departure_timeout=20
                    )
                ),
                timeout=5
            )

    except api.TwirpError as error:

        raise LiveKitServiceError(
            "Unable to create LiveKit room."
        ) from error

    except (ClientError, TimeoutError) as error:

        raise LiveKitServiceError(
            "Unable to connect to LiveKit."
        ) from error