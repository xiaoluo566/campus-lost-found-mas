from fastapi import APIRouter

from app.schemas.common import ApiResponse
from app.schemas.stats_schema import StatsOverviewDTO
from app.services.stats_service import StatsService
from .deps import Database

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/overview")
def overview(db: Database) -> ApiResponse[StatsOverviewDTO]:
    return ApiResponse(data=StatsService(db).overview())
