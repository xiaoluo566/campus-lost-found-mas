from fastapi import APIRouter

from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])

# TODO(Member B) 接入正式请求校验、权限控制和响应模型。


@router.get("", status_code=501)
def list_notifications() -> None:
    NotificationService.unavailable()


@router.patch("/{notification_id}/read", status_code=501)
def mark_read(notification_id: str) -> None:
    NotificationService.unavailable()
