from typing import NoReturn

from app.core.exceptions import AppError


class StatsService:
    # TODO(Member B) 按统计口径汇总物品与协商数据。
    @staticmethod
    def unavailable() -> NoReturn:
        raise AppError(501, "Member B: stats is not implemented yet")
