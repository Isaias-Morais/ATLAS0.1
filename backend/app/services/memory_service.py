import re
import unicodedata
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.config.config import MEMORY_MAX_ITEMS_IN_PROMPT
from backend.app.models.memory import UserMemory
from backend.app.repositories.memory_repository import (
    create_memory,
    delete_all_memories_by_user,
    delete_memory,
    get_memory_by_id,
    get_memory_by_user_and_key,
    list_memories_by_user,
    update_memory,
)
from backend.app.security.privacy import contains_sensitive_secret

_STOPWORDS = {
    "a", "as", "o", "os", "um", "uma", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "para", "por", "com", "sem", "que",
    "eu", "meu", "minha", "voce", "atlas", "qual", "quais", "como", "isso",
    "isto", "esse", "essa", "ele", "ela", "ser", "ter", "fazer", "esta",
}

_EXTRACTION_RULES = (
    (
        re.compile(r"\b(?:meu nome é|me chamo)\s+([^.!?\n,;]+)", re.IGNORECASE),
        "identidade",
        "user_name",
        "O nome do usuário é {value}",
    ),
    (
        re.compile(r"\bminha m[uú]sica favorita [eé]\s+([^.!?\n;]+)", re.IGNORECASE),
        "preferencia",
        "favorite_music",
        "A música favorita do usuário é {value}",
    ),
    (
        re.compile(r"\bmeu estilo(?: musical)? favorito [eé]\s+([^.!?\n;]+)", re.IGNORECASE),
        "preferencia",
        "favorite_music_style",
        "O estilo favorito do usuário é {value}",
    ),
    (
        re.compile(r"\beu gosto de\s+([^.!?\n;]+)", re.IGNORECASE),
        "preferencia",
        None,
        "O usuário gosta de {value}",
    ),
    (
        re.compile(r"\b(?:eu\s+)?prefiro\s+([^.!?\n;]+)", re.IGNORECASE),
        "preferencia",
        None,
        "O usuário prefere {value}",
    ),
    (
        re.compile(r"\blembr[ae] que eu\s+([^.!?\n;]+)", re.IGNORECASE),
        "fato",
        None,
        "O usuário informou que {value}",
    ),
)


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _slugify(text: str) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", text)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
    return slug[:60] or "item"


def _tokenize(text: str) -> set[str]:
    ascii_text = (
        unicodedata.normalize("NFKD", text)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    tokens = re.findall(r"[a-z0-9]{3,}", ascii_text)
    return {t for t in tokens if t not in _STOPWORDS}


def save_memory(
    db: Session,
    user_id: int,
    content: str,
    category: str = "fato",
    memory_key: str | None = None,
    source_conversation_id: str | None = None,
    expires_at: datetime | None = None,
) -> UserMemory:
    clean_content = content.strip() if content else ""
    if not clean_content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O conteúdo da memória não pode estar vazio.",
        )

    if contains_sensitive_secret(clean_content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conteúdo sensível não pode ser armazenado na memória.",
        )

    clean_category = category.strip()[:50] if category and category.strip() else "fato"
    clean_key = memory_key.strip()[:100] if memory_key and memory_key.strip() else None
    normalized_expires = _normalize_utc(expires_at) if expires_at is not None else None

    if clean_key is not None:
        existing = get_memory_by_user_and_key(
            db=db,
            user_id=user_id,
            memory_key=clean_key,
        )
        if existing is not None:
            existing.content = clean_content
            existing.category = clean_category
            existing.source_conversation_id = source_conversation_id
            existing.expires_at = normalized_expires
            existing.updated_at = datetime.now(timezone.utc)
            return update_memory(db=db, memory=existing)

    memory = UserMemory(
        user_id=user_id,
        category=clean_category,
        memory_key=clean_key,
        content=clean_content,
        source_conversation_id=source_conversation_id,
        expires_at=normalized_expires,
    )
    return create_memory(db=db, memory=memory)


def extract_and_store_from_message(
    db: Session,
    user_id: int,
    text: str,
    conversation_id: str | None = None,
) -> list[UserMemory]:
    if not text or not text.strip():
        return []

    if contains_sensitive_secret(text):
        return []

    stored: list[UserMemory] = []
    for pattern, category, fixed_key, template in _EXTRACTION_RULES:
        for match in pattern.finditer(text):
            raw_value = match.group(1).strip(" \t\r\n.,!?;:\"'")
            if len(raw_value) < 2:
                continue
            if contains_sensitive_secret(raw_value):
                continue

            key = fixed_key or f"{category}_{_slugify(raw_value)}"
            content = template.format(value=raw_value)
            saved = save_memory(
                db=db,
                user_id=user_id,
                content=content,
                category=category,
                memory_key=key,
                source_conversation_id=conversation_id,
            )
            stored.append(saved)

    return stored


def retrieve_relevant_memories(
    db: Session,
    user_id: int,
    query_text: str,
    limit: int = MEMORY_MAX_ITEMS_IN_PROMPT,
) -> list[dict[str, str]]:
    if limit <= 0:
        return []

    memories = list_memories_by_user(db=db, user_id=user_id)
    if not memories:
        return []

    now_utc = datetime.now(timezone.utc)
    query_tokens = _tokenize(query_text or "")

    scored: list[tuple[int, datetime, UserMemory]] = []
    for memory in memories:
        if memory.expires_at is not None:
            exp_utc = _normalize_utc(memory.expires_at)
            if exp_utc <= now_utc:
                continue

        memory_tokens = _tokenize(
            f"{memory.content} {memory.category} {memory.memory_key or ''}"
        )
        overlap = len(query_tokens & memory_tokens)
        updated_utc = _normalize_utc(memory.updated_at)
        scored.append((overlap, updated_utc, memory))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)

    return [
        {"category": item[2].category, "content": item[2].content}
        for item in scored[:limit]
    ]


def list_memories_service(db: Session, user_id: int) -> list[UserMemory]:
    return list_memories_by_user(db=db, user_id=user_id)


def delete_memory_service(db: Session, memory_id: int, user_id: int) -> None:
    memory = get_memory_by_id(db=db, memory_id=memory_id)
    if memory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memória não encontrada.",
        )
    if memory.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado à memória de outro usuário.",
        )
    delete_memory(db=db, memory=memory)


def delete_all_memories_service(db: Session, user_id: int) -> None:
    delete_all_memories_by_user(db=db, user_id=user_id)
