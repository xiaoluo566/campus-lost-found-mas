from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.schemas.common import ApiResponse
from app.schemas.notification_schema import NotificationDTO, NotificationListDTO
from app.services.notification_service import NotificationService
from .deps import CurrentUser, Database

router = APIRouter(prefix="/notifications", tags=["notifications"])
Key = Annotated[int, Path(gt=0, le=2**63 - 1)]


@router.get("")
def list_notifications(
    user: CurrentUser,
    db: Database,
    unread_only: Annotated[bool, Query()] = False,
) -> ApiResponse[NotificationListDTO]:
    result = NotificationService(db).list_for_user(user.id, unread_only)
    return ApiResponse(data=NotificationListDTO.model_validate(result))


@router.patch("/{notification_id}/read")
def mark_read(notification_id: Key, user: CurrentUser,
              db: Database) -> ApiResponse[NotificationDTO]:
    result = NotificationService(db).mark_read(user.id, notification_id)
    return ApiResponse(data=result)
