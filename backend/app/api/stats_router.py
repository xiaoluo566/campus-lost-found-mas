from fastapi import APIRouter

from app.services.stats_service import StatsService

router = APIRouter(prefix="/stats", tags=["stats"])

# TODO(Member B) 接入正式请求校验、权限控制和响应模型。


@router.get("/overview", status_code=501)
def overview() -> None:
    StatsService.unavailable()
