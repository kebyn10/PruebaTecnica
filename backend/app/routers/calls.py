from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response
)
import uuid

from sqlalchemy.orm import Session
from app.services.livekit_service import LiveKitServiceError
from app.core.database import get_db

from app.core.dependencies import (
    get_current_user,
    require_trusted_origin
)

from app.models.user import User

from app.schemas.call import (
    CallCreate,
    CallResponse,
    CallContactResponse,
    CallTokenResponse
)

from app.services.call_service import (
    create_call,
    get_incoming_calls,
    list_calls,
    list_call_contacts,
    get_call_by_id,
    accept_call,
    reject_call,
    cancel_call,
    create_call_token,
    sync_call,
    end_call,
    CallParticipantNotFoundError,
    InvalidCallError,
    UserBusyError,
    CallNotFoundError,
    CallPermissionError,
    InvalidCallStateError
)


router = APIRouter(
    prefix="/calls",
    tags=["Calls"]
)


@router.post(
    "",
    response_model=CallResponse,
    status_code=201,
    dependencies=[Depends(require_trusted_origin)]
)
def create(
    data: CallCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    try:
        return create_call(
            db,
            current_user,
            data.receiver_id
        )

    except CallParticipantNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Participant unavailable."
        )

    except InvalidCallError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except UserBusyError:
        raise HTTPException(
            status_code=409,
            detail="One of the participants is busy."
        )


@router.get(
    "/incoming",
    response_model=list[CallResponse]
)
def incoming(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_incoming_calls(db, current_user)


@router.get(
    "/contacts",
    response_model=list[CallContactResponse]
)
def contacts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return list_call_contacts(db, current_user)


@router.get(
    "",
    response_model=list[CallResponse]
)
def history(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return list_calls(
        db,
        current_user,
        offset,
        limit
    )




def execute_call_action(
    action,
    db: Session,
    call_id: uuid.UUID,
    current_user: User
) -> CallResponse:

    try:
        return CallResponse.model_validate(
            action(db, call_id, current_user)
        )

    except CallNotFoundError:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Call not found."
        )

    except CallPermissionError as error:
        db.rollback()

        raise HTTPException(
            status_code=403,
            detail=str(error)
        )

    except InvalidCallStateError as error:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )



@router.post(
    "/{call_id}/accept",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def accept(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    try:
        return execute_call_action(
            accept_call,
            db,
            call_id,
            current_user
        )

    except LiveKitServiceError:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Unable to create LiveKit room."
        )
    
@router.post(
    "/{call_id}/reject",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def reject(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return execute_call_action(
        reject_call,
        db,
        call_id,
        current_user
    )



@router.post(
    "/{call_id}/cancel",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def cancel(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return execute_call_action(
        cancel_call,
        db,
        call_id,
        current_user
    )



@router.get(
    "/{call_id}",
    response_model=CallResponse
)
def get_by_id(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return execute_call_action(
        get_call_by_id,
        db,
        call_id,
        current_user
    )





@router.post(
    "/{call_id}/token",
    response_model=CallTokenResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def token(
    call_id: uuid.UUID,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    try:
        credentials = create_call_token(
            db,
            call_id,
            current_user
        )

        response.headers["Cache-Control"] = "no-store"

        return credentials

    except CallNotFoundError:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Call not found."
        )

    except InvalidCallStateError as error:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

@router.post(
    "/{call_id}/sync",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def sync(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    try:
        return execute_call_action(
            sync_call,
            db,
            call_id,
            current_user
        )

    except LiveKitServiceError:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="LiveKit service unavailable."
        )   





@router.post(
    "/{call_id}/end",
    response_model=CallResponse,
    dependencies=[Depends(require_trusted_origin)]
)
def end(
    call_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    try:
        return execute_call_action(
            end_call,
            db,
            call_id,
            current_user
        )

    except LiveKitServiceError:
        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Unable to close LiveKit room."
        )