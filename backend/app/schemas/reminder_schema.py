from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ReminderCreate(BaseModel):
    title: str
    description: str | None = None
    remind_at: datetime


class ReminderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    description: str | None = None
    remind_at: datetime
    completed: bool | None = None
    created_at: datetime



class ReminderUpdate(BaseModel):
    title: str
    description: str | None = None
    remind_at: datetime
    completed: bool