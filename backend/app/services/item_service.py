from typing import NoReturn

from app.core.exceptions import AppError


class ItemService:
    # TODO(Member B) 实现物品读写、权限和状态校验、图片上传及脱敏。
    @staticmethod
    def unavailable() -> NoReturn:
        raise AppError(501, "Member B: items is not implemented yet")
