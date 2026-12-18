from typing import NoReturn

from app.core.exceptions import AppError


class AdminService:
    # TODO(Member B) 校验管理员权限与升级状态，在同一事务内完成终审和审计。
    @staticmethod
    def unavailable() -> NoReturn:
        raise AppError(501, "Member B: admin is not implemented yet")
