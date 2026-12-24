from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.orm_models import ItemORM, NegotiationORM
from app.schemas.stats_schema import StatsOverviewDTO


class StatsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def overview(self) -> StatsOverviewDTO:
        total_items = self.db.scalar(select(func.count()).select_from(ItemORM)) or 0
        open_counts = self.db.execute(
            select(ItemORM.item_type, func.count())
            .where(ItemORM.status == "open")
            .group_by(ItemORM.item_type)
        )
        open_by_type = {item_type: count for item_type, count in open_counts}
        total_negotiations = self.db.scalar(
            select(func.count()).select_from(NegotiationORM)
        ) or 0
        approved = self.db.scalar(
            select(func.count()).select_from(NegotiationORM).where(
                NegotiationORM.state.in_(("APPROVED", "COMPLETED"))
            )
        ) or 0
        average_rounds = self.db.scalar(select(func.avg(NegotiationORM.round_count))) or 0.0
        return StatsOverviewDTO(
            total_items=total_items,
            open_lost=open_by_type.get("lost", 0),
            open_found=open_by_type.get("found", 0),
            total_negotiations=total_negotiations,
            approved_or_completed=approved,
            recovery_rate=approved / total_negotiations if total_negotiations else 0.0,
            avg_bargain_rounds=float(average_rounds),
        )
