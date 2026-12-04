from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MemoryCreate(BaseModel):
    content: str
    category: str = "fato"
    memory_key: str | None = None
    expires_at: datetime | None = None


class MemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    category: str
    memory_key: str | None = None
    content: str
    source_conversation_id: str | None = None
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None = None
