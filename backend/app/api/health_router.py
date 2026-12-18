from fastapi import APIRouter

from app.schemas.common import ApiResponse
from .deps import Agents, Config

router = APIRouter(tags=["健康检查"])


@router.get("/health")
def health(service: Agents, settings: Config) -> ApiResponse[dict]:
    service.health()
    return ApiResponse(data={"status": "healthy", "database": "ok",
                             "llm_mode": settings.llm_mode, "version": "1.0.0"})
