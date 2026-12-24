from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.infrastructure.orm_models import NotificationORM
from app.schemas.notification_schema import NotificationDTO


class NotificationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_for_user(self, user_id: int, unread_only: bool = False) -> dict:
        query = select(NotificationORM).where(NotificationORM.user_id == user_id)
        unread_count = self.db.scalar(
            select(func.count()).select_from(NotificationORM).where(
                NotificationORM.user_id == user_id,
                NotificationORM.is_read.is_(False),
            )
        ) or 0
        if unread_only:
            query = query.where(NotificationORM.is_read.is_(False))
        rows = self.db.scalars(
            query.order_by(NotificationORM.created_at.desc(), NotificationORM.id.desc())
        )
        return {"items": [NotificationDTO.model_validate(row) for row in rows],
                "unread_count": unread_count}

    def mark_read(self, user_id: int, notification_id: int) -> NotificationDTO:
        notification = self.db.get(NotificationORM, notification_id)
        if notification is None:
            raise AppError(404, "通知不存在")
        if notification.user_id != user_id:
            raise AppError(403, "仅通知接收人可标记已读")
        if not notification.is_read:
            notification.is_read = True
            self.db.commit()
            self.db.refresh(notification)
        return NotificationDTO.model_validate(notification)
