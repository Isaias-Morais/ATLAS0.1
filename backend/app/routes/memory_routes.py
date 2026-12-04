from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.schemas.memory_schema import MemoryCreate, MemoryResponse
from backend.app.security.auth import get_current_user_id
from backend.app.services.memory_service import (
    delete_all_memories_service,
    delete_memory_service,
    list_memories_service,
    save_memory,
)

router = APIRouter(
    prefix="/memories",
    tags=["Memories"],
)


@router.get("/", response_model=list[MemoryResponse])
def list_memories(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return list_memories_service(db=db, user_id=user_id)


@router.post("/", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
def create_memory(
    payload: MemoryCreate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    return save_memory(
        db=db,
        user_id=user_id,
        content=payload.content,
        category=payload.category,
        memory_key=payload.memory_key,
        expires_at=payload.expires_at,
    )


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_memory(
    memory_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    delete_memory_service(db=db, memory_id=memory_id, user_id=user_id)


@router.delete("/", status_code=status.HTTP_204_NO_CONTENT)
def delete_all_memories(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    delete_all_memories_service(db=db, user_id=user_id)
