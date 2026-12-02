import uuid
import asyncio
from datetime import datetime, timezone,timedelta

from sqlalchemy import select, or_,update
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.models.call import Call, CallStatus


from app.core.config import (
    LIVEKIT_URL,
    CALL_RING_TIMEOUT_SECONDS,
    CALL_CONNECTION_DEADLINE_SECONDS
)
from app.services.livekit_service import (
    generate_token,
    get_active_participants,
    close_room,
    create_room
)
ACTIVE_CALL_STATUSES = (
    CallStatus.RINGING,
    CallStatus.CONNECTING,
    CallStatus.IN_PROGRESS
)


class CallParticipantNotFoundError(Exception):
    pass


class InvalidCallError(Exception):
    pass


class UserBusyError(Exception):
    pass


def create_call(
    db: Session,
    caller: User,
    receiver_id: uuid.UUID
) -> Call:

    if caller.id == receiver_id:
        raise InvalidCallError(
            "You cannot call yourself."
        )

    participant_ids = [caller.id, receiver_id]

    expire_unanswered_calls(db, participant_ids)


    statement = (
        select(User)
        .where(User.id.in_(participant_ids))
        .order_by(User.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    participants = {
        user.id: user
        for user in db.scalars(statement).all()
    }

    caller = participants.get(caller.id)
    receiver = participants.get(receiver_id)

    if (
        caller is None
        or receiver is None
        or not caller.is_active
        or not receiver.is_active
    ):
        raise CallParticipantNotFoundError()

    if caller.role == receiver.role:
        raise InvalidCallError(
        "Calls must be between administrators and residents."
    )

    reconcile_active_calls(db, participant_ids)

    busy_statement = (
        select(Call.id)
        .where(
            Call.status.in_(ACTIVE_CALL_STATUSES),
            or_(
                Call.caller_id.in_(participant_ids),
                Call.receiver_id.in_(participant_ids)
            )
        )
        .limit(1)
    )

    if db.scalar(busy_statement) is not None:
        raise UserBusyError()

    call = Call(
        caller_id=caller.id,
        receiver_id=receiver.id,
        room_name=f"call-{uuid.uuid4()}",
        status=CallStatus.RINGING,
        requested_at=datetime.now(timezone.utc)
    )

    db.add(call)
    db.commit()
    db.refresh(call)

    return call

def get_incoming_calls(
    db: Session,
    user: User
) -> list[Call]:

    expire_unanswered_calls(db, [user.id])

    statement = (
        select(Call)
        .where(
            Call.receiver_id == user.id,
            Call.status == CallStatus.RINGING
        )
        .order_by(Call.requested_at.desc())
    )

    return list(db.scalars(statement).all())
def list_calls(
    db: Session,
    user: User,
    offset: int = 0,
    limit: int = 100
) -> list[Call]:

    expire_unanswered_calls(db, [user.id])

    statement = (
        select(Call)
        .where(
            or_(
                Call.caller_id == user.id,
                Call.receiver_id == user.id
            )
        )
        .order_by(Call.requested_at.desc(), Call.id)
        .offset(offset)
        .limit(limit)
    )

    return list(db.scalars(statement).all())

def list_call_contacts(
    db: Session,
    user: User
) -> list[User]:

    target_role = (
        UserRole.USER
        if user.role == UserRole.ADMIN
        else UserRole.ADMIN
    )

    statement = (
        select(User)
        .where(
            User.role == target_role,
            User.is_active.is_(True)
        )
        .order_by(User.name)
    )

    return list(db.scalars(statement).all())




class CallNotFoundError(Exception):
    pass


class CallPermissionError(Exception):
    pass


class InvalidCallStateError(Exception):
    pass



def get_call_by_id(
    db: Session,
    call_id: uuid.UUID,
    user: User,
    lock: bool = False
) -> Call:

    expire_unanswered_calls(db, [user.id])

    statement = (
        select(Call)
        .where(
            Call.id == call_id,
            or_(
                Call.caller_id == user.id,
                Call.receiver_id == user.id
            )
        )
    )

    if lock:
        statement = (
            statement.with_for_update()
            .execution_options(populate_existing=True)
        )

    call = db.scalar(statement)

    if call is None:
        raise CallNotFoundError()

    return call

def accept_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.receiver_id != user.id:
        raise CallPermissionError(
            "Only the receiver can accept the call."
        )

    if call.status != CallStatus.RINGING:
        raise InvalidCallStateError(
            "The call is not ringing."
        )

    asyncio.run(
        create_room(call.room_name)
    )

    call.status = CallStatus.CONNECTING

    db.commit()
    db.refresh(call)

    return call


def reject_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.receiver_id != user.id:
        raise CallPermissionError(
            "Only the receiver can reject the call."
        )

    if call.status != CallStatus.RINGING:
        raise InvalidCallStateError(
            "The call is not ringing."
        )

    call.status = CallStatus.REJECTED
    call.ended_at = datetime.now(timezone.utc)
    call.duration_seconds = 0

    db.commit()
    db.refresh(call)

    return call



def cancel_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.caller_id != user.id:
        raise CallPermissionError(
            "Only the caller can cancel the call."
        )

    if call.status != CallStatus.RINGING:
        raise InvalidCallStateError(
            "The call is not ringing."
        )

    call.status = CallStatus.CANCELED
    call.ended_at = datetime.now(timezone.utc)
    call.duration_seconds = 0

    db.commit()
    db.refresh(call)

    return call


def create_call_token(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> dict[str, str]:

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.status not in (
        CallStatus.CONNECTING,
        CallStatus.IN_PROGRESS
    ):
        raise InvalidCallStateError(
            "The call is not available for connection."
        )

    token = generate_token(
        identity=str(user.id),
        room_name=call.room_name
    )

    db.commit()

    return {
        "server_url": LIVEKIT_URL,
        "participant_token": token
    }

def reconcile_call(call: Call) -> None:

    if call.status not in (
        CallStatus.CONNECTING,
        CallStatus.IN_PROGRESS
    ):
        return

    expected_participants = {
        str(call.caller_id),
        str(call.receiver_id)
    }

    participants = asyncio.run(
        get_active_participants(
            call.room_name,
            active_only=(
                call.status == CallStatus.CONNECTING
            )
        )
    )

    now = datetime.now(timezone.utc)

    both_present = expected_participants.issubset(
        participants
    )

    if call.status == CallStatus.CONNECTING:

        if both_present:

            call.status = CallStatus.IN_PROGRESS
            call.started_at = now

        elif (
            now - call.requested_at
        ).total_seconds() >= CALL_CONNECTION_DEADLINE_SECONDS:

            asyncio.run(
                close_room(call.room_name)
            )

            call.status = CallStatus.FAILED
            call.ended_at = datetime.now(timezone.utc)
            call.duration_seconds = 0

    elif call.status == CallStatus.IN_PROGRESS:

        if not both_present:

            asyncio.run(
                close_room(call.room_name)
            )

            now = datetime.now(timezone.utc)

            call.status = CallStatus.COMPLETED
            call.ended_at = now

            call.duration_seconds = max(
                0,
                int(
                    (now - call.started_at).total_seconds()
                )
            )


def sync_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    reconcile_call(call)

    db.commit()
    db.refresh(call)

    return call


def end_call(
    db: Session,
    call_id: uuid.UUID,
    user: User
) -> Call:

    call = get_call_by_id(
        db,
        call_id,
        user,
        lock=True
    )

    if call.status not in (
        CallStatus.CONNECTING,
        CallStatus.IN_PROGRESS
    ):
        raise InvalidCallStateError(
            "The call cannot be ended."
        )

    asyncio.run(
        close_room(call.room_name)
    )

    now = datetime.now(timezone.utc)

    call.ended_at = now

    if call.started_at is not None:

        call.duration_seconds = max(
            0,
            int(
                (now - call.started_at).total_seconds()
            )
        )

        call.status = CallStatus.COMPLETED

    else:

        call.duration_seconds = 0
        call.status = CallStatus.CANCELED

    db.commit()
    db.refresh(call)

    return call



def expire_unanswered_calls(
    db: Session,
    participant_ids: list[uuid.UUID]
) -> None:

    now = datetime.now(timezone.utc)

    cutoff = now - timedelta(
        seconds=CALL_RING_TIMEOUT_SECONDS
    )

    statement = (
        update(Call)
        .where(
            Call.status == CallStatus.RINGING,
            Call.requested_at <= cutoff,
            or_(
                Call.caller_id.in_(participant_ids),
                Call.receiver_id.in_(participant_ids)
            )
        )
        .values(
            status=CallStatus.MISSED,
            ended_at=now,
            duration_seconds=0
        )
    )

    db.execute(statement)
    db.commit()




def reconcile_active_calls(
    db: Session,
    participant_ids: list[uuid.UUID]
) -> None:

    statement = (
        select(Call)
        .where(
            Call.status.in_(
                (
                    CallStatus.CONNECTING,
                    CallStatus.IN_PROGRESS
                )
            ),
            or_(
                Call.caller_id.in_(participant_ids),
                Call.receiver_id.in_(participant_ids)
            )
        )
        .order_by(Call.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    calls = db.scalars(statement).all()

    for call in calls:
        reconcile_call(call)

    db.flush()