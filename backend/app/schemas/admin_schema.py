from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AdminHandoverPlanInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    meeting_point: str = Field(min_length=1, max_length=64)
    time_slot: str = Field(min_length=1)


class AdminDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]
    note: str = ""
    handover_plan: AdminHandoverPlanInput | None = None
