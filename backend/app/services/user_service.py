from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from backend.app.models.user import User
from backend.app.repositories.user_repository import (
    create_user,
    get_user_by_id,
    get_user_by_email,
    update_user,
    delete_user,
)
from backend.app.security.password import hash_password


def _ensure_user_ownership(user_id: int, current_user_id: int) -> None:
    """Garante que o usuário autenticado só acesse ou altere a própria conta."""
    if user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado a recursos de outro usuário",
        )


def _normalize_user_inputs(name: str, email: str) -> tuple[str, str]:
    """Normaliza nome e e-mail na camada de serviço (defesa em profundidade além do schema)."""
    return name.strip(), email.strip().lower()


def create_user_service(
    db: Session,
    name: str,
    email: str,
    password: str
):
    name, email = _normalize_user_inputs(name, email)

    if get_user_by_email(db, email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email já cadastrado",
        )

    hashed_password = hash_password(password)

    user = User(
        name=name,
        email=email,
        password_hash=hashed_password
    )

    try:
        return create_user(db, user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email já cadastrado",
        )


def get_user_service(db: Session, user_id: int, current_user_id: int):
    _ensure_user_ownership(user_id, current_user_id)

    user = get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Usuário não encontrado"
        )

    return user


def get_all_users_service(db: Session, current_user_id: int):
    """Retorna apenas o próprio usuário autenticado para evitar exposição de PII."""
    user = get_user_by_id(db, current_user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Usuário não encontrado"
        )

    return [user]


def update_user_service(
        db: Session,
        user_id: int,
        current_user_id: int,
        name: str,
        email: str
):
    _ensure_user_ownership(user_id, current_user_id)
    name, email = _normalize_user_inputs(name, email)

    user = get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Usuário não encontrado"
        )

    existing_user = get_user_by_email(db, email)
    if existing_user is not None and existing_user.id != user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email já cadastrado",
        )

    try:
        return update_user(
            db=db,
            user=user,
            name=name,
            email=email
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email já cadastrado",
        )


def delete_user_service(db: Session, user_id: int, current_user_id: int):
    _ensure_user_ownership(user_id, current_user_id)

    user = get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Usuário não encontrado"
        )

    delete_user(db, user)