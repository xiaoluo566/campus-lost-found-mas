from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class NotificationDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    negotiation_id: int | None
    category: Literal["match_found", "negotiation_update", "escalation", "handover"]
    title: str
    body: str
    is_read: bool
    created_at: datetime


class NotificationListDTO(BaseModel):
    items: list[NotificationDTO]
    unread_count: int
