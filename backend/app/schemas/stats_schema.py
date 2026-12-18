from pydantic import BaseModel


class StatsOverviewDTO(BaseModel):
    total_items: int
    open_lost: int
    open_found: int
    total_negotiations: int
    approved_or_completed: int
    recovery_rate: float
    avg_bargain_rounds: float
