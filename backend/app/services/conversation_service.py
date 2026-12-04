from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.config.config import (
    CONVERSATION_HISTORY_LIMIT,
    CONVERSATION_HISTORY_MAX_CHARS,
)
from backend.app.models.conversation import Conversation, ConversationMessage
from backend.app.repositories.conversation_repository import (
    create_conversation,
    create_message,
    delete_conversation,
    get_conversation_by_id,
    list_conversations_by_user,
    list_messages_by_conversation,
    update_conversation,
)
from backend.app.security.privacy import sanitize_for_history


def _get_owned_conversation(
    db: Session,
    conversation_id: str,
    user_id: int,
) -> Conversation:
    conversation = get_conversation_by_id(db=db, conversation_id=conversation_id)
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversa não encontrada.",
        )
    if conversation.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado à conversa de outro usuário.",
        )
    return conversation


def create_conversation_service(
    db: Session,
    user_id: int,
    title: str | None = None,
    private_mode: bool = False,
) -> Conversation:
    clean_title = title.strip()[:150] if title and title.strip() else None
    conversation = Conversation(
        user_id=user_id,
        title=clean_title,
        private_mode=private_mode,
    )
    return create_conversation(db=db, conversation=conversation)


def get_or_create_conversation(
    db: Session,
    user_id: int,
    conversation_id: str | None = None,
    title_hint: str | None = None,
    private_mode: bool = False,
) -> Conversation:
    if conversation_id is not None:
        return _get_owned_conversation(
            db=db,
            conversation_id=conversation_id,
            user_id=user_id,
        )

    clean_title = title_hint.strip()[:80] if title_hint and title_hint.strip() else None
    conversation = Conversation(
        user_id=user_id,
        title=clean_title,
        private_mode=private_mode,
    )
    return create_conversation(db=db, conversation=conversation)


def list_conversations_service(db: Session, user_id: int) -> list[Conversation]:
    return list_conversations_by_user(db=db, user_id=user_id)


def get_conversation_messages_service(
    db: Session,
    conversation_id: str,
    user_id: int,
) -> list[ConversationMessage]:
    _get_owned_conversation(db=db, conversation_id=conversation_id, user_id=user_id)
    return list_messages_by_conversation(db=db, conversation_id=conversation_id)


def delete_conversation_service(
    db: Session,
    conversation_id: str,
    user_id: int,
) -> None:
    conversation = _get_owned_conversation(
        db=db,
        conversation_id=conversation_id,
        user_id=user_id,
    )
    delete_conversation(db=db, conversation=conversation)


def get_recent_history_for_ai(
    db: Session,
    conversation_id: str,
    user_id: int,
    limit: int = CONVERSATION_HISTORY_LIMIT,
    max_chars: int = CONVERSATION_HISTORY_MAX_CHARS,
) -> list[dict[str, str]]:
    _get_owned_conversation(db=db, conversation_id=conversation_id, user_id=user_id)
    messages = list_messages_by_conversation(db=db, conversation_id=conversation_id)

    if limit <= 0 or max_chars <= 0 or not messages:
        return []

    recent_candidates = messages[-limit:]
    selected_reversed: list[ConversationMessage] = []
    total_chars = 0

    for msg in reversed(recent_candidates):
        msg_len = len(msg.content)
        if total_chars + msg_len > max_chars:
            break
        selected_reversed.append(msg)
        total_chars += msg_len

    selected = list(reversed(selected_reversed))
    return [
        {
            "role": m.role,
            "content": m.content,
            "response_type": m.response_type or "",
        }
        for m in selected
    ]


def record_turn(
    db: Session,
    conversation: Conversation,
    user_id: int,
    user_text: str,
    assistant_text: str,
    response_type: str,
    action_name: str | None = None,
) -> None:
    if conversation.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado à conversa de outro usuário.",
        )

    sanitized_user = sanitize_for_history(user_text)
    sanitized_assistant = sanitize_for_history(assistant_text)

    user_msg = ConversationMessage(
        conversation_id=conversation.id,
        user_id=user_id,
        role="user",
        content=sanitized_user,
    )
    create_message(db=db, message=user_msg)

    assistant_msg = ConversationMessage(
        conversation_id=conversation.id,
        user_id=user_id,
        role="assistant",
        content=sanitized_assistant,
        response_type=response_type,
        action_name=action_name,
    )
    create_message(db=db, message=assistant_msg)

    conversation.awaiting_clarification = response_type == "clarification"
    conversation.updated_at = datetime.now(timezone.utc)
    update_conversation(db=db, conversation=conversation)
