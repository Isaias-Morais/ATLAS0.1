from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.schemas.conversation_schema import (
    ConversationCreate,
    ConversationMessageResponse,
    ConversationResponse,
)
from backend.app.security.auth import get_current_user_id
from backend.app.services.conversation_service import (
    create_conversation_service,
    delete_conversation_service,
    get_conversation_messages_service,
    list_conversations_service,
)

router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"],
)


@router.post("/", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return create_conversation_service(
        db=db,
        user_id=user_id,
        title=payload.title,
        private_mode=payload.private_mode,
    )


@router.get("/", response_model=list[ConversationResponse])
def list_conversations(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return list_conversations_service(db=db, user_id=user_id)


@router.get("/{conversation_id}/messages", response_model=list[ConversationMessageResponse])
def get_conversation_messages(
    conversation_id: str,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return get_conversation_messages_service(
        db=db,
        conversation_id=conversation_id,
        user_id=user_id,
    )


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: str,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    delete_conversation_service(
        db=db,
        conversation_id=conversation_id,
        user_id=user_id,
    )
