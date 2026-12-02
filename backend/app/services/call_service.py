import uuid
from datetime import datetime, timezone

from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.models.call import Call, CallStatus


from app.core.config import LIVEKIT_URL
from app.services.livekit_service import generate_token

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