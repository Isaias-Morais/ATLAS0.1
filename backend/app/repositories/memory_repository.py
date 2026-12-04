from sqlalchemy.orm import Session

from backend.app.models.memory import UserMemory


def create_memory(db: Session, memory: UserMemory) -> UserMemory:
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return memory


def get_memory_by_id(db: Session, memory_id: int) -> UserMemory | None:
    return (
        db.query(UserMemory)
        .filter(UserMemory.id == memory_id)
        .first()
    )


def get_memory_by_user_and_key(
    db: Session,
    user_id: int,
    memory_key: str,
) -> UserMemory | None:
    return (
        db.query(UserMemory)
        .filter(
            UserMemory.user_id == user_id,
            UserMemory.memory_key == memory_key,
        )
        .first()
    )


def list_memories_by_user(db: Session, user_id: int) -> list[UserMemory]:
    return (
        db.query(UserMemory)
        .filter(UserMemory.user_id == user_id)
        .order_by(UserMemory.updated_at.desc(), UserMemory.id.desc())
        .all()
    )


def update_memory(db: Session, memory: UserMemory) -> UserMemory:
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return memory


def delete_memory(db: Session, memory: UserMemory) -> None:
    db.delete(memory)
    db.commit()


def delete_all_memories_by_user(db: Session, user_id: int) -> int:
    deleted = (
        db.query(UserMemory)
        .filter(UserMemory.user_id == user_id)
        .delete()
    )
    db.commit()
    return deleted
