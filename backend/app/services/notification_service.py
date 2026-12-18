from typing import NoReturn

from app.core.exceptions import AppError


class NotificationService:
    # TODO(Member B) 按接收人查询通知并校验已读操作权限。
    @staticmethod
    def unavailable() -> NoReturn:
        raise AppError(501, "Member B: notifications is not implemented yet")
