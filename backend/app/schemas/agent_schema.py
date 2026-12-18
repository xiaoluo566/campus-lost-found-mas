from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.agents.scoring import CAMPUS_ZONES, valid_slot
from app.domain.entities import NegotiationRecord
from app.domain.enums import AdminDecision, AgentPerformative, ArbiterDecision, ItemCategory, NegotiationState
from .item_schema import HandoverPreferenceDTO, ItemPublicDTO


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Identifier = Annotated[int, Field(strict=True, gt=0, le=2**63-1)]


class ExtractRequest(Input):
    text: str = Field(min_length=1, max_length=4000)


class FeaturesDTO(BaseModel):
    category: ItemCategory
    color: str
    brand: str
    campus_zone: str
    tags: list[str]
    source: Literal["offline_heuristic", "llm_live", "llm_cache"]


class StartRequest(Input):
    lost_item_id: Identifier
    found_item_id: Identifier


class Answer(Input):
    challenge_id: Identifier
    answer: Annotated[str, StringConstraints(min_length=1, max_length=512)] = Field(repr=False)


class SeekerPreferences(HandoverPreferenceDTO):
    model_config = ConfigDict(extra="forbid")
    urgency: float = Field(default=0.5, ge=0, le=1)

    @field_validator("preferred_zones")
    @classmethod
    def safe_locations(cls, values: list[str]) -> list[str]:
        if len(values) > 10 or any(v not in CAMPUS_ZONES for v in values):
            raise ValueError("请选择校园安全交接点")
        return values

    @field_validator("preferred_slots")
    @classmethod
    def safe_times(cls, values: list[str]) -> list[str]:
        if len(values) > 20 or not all(map(valid_slot, values)):
            raise ValueError("交接时段格式错误")
        return values


class RespondRequest(Input):
    answers: list[Answer] = Field(min_length=1, max_length=3)
    seeker_preferences: SeekerPreferences = Field(default_factory=SeekerPreferences)


class DemoItemsDTO(BaseModel):
    lost_items: list[ItemPublicDTO]
    found_items: list[ItemPublicDTO]


class MatchBreakdownDTO(BaseModel):
    category_score: float
    text_score: float
    spatial_score: float
    temporal_score: float
    attribute_score: float


class MatchCandidateDTO(BaseModel):
    found_item: ItemPublicDTO
    total_score: float
    breakdown: MatchBreakdownDTO
    explanation: str


class MatchResultDTO(BaseModel):
    lost_item: ItemPublicDTO
    candidates: list[MatchCandidateDTO]


class ChallengePublicDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    question: str
    answer_score: float | None
    is_passed: bool


class AgentMessageDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    round_no: int
    sender_agent: str
    receiver_agent: str
    performative: AgentPerformative
    summary: str
    content: dict
    created_at: datetime


class HandoverPlanDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    meeting_point: str
    time_slot: str
    utility_seeker: float
    utility_finder: float
    round_agreed: int
    finder_confirmed: bool
    seeker_confirmed: bool
    updated_at: datetime


class NegotiationSessionDTO(BaseModel):
    id: int
    lost_item_id: int
    found_item_id: int
    seeker_id: int
    finder_id: int
    state: NegotiationState
    match_score: float
    match_breakdown: MatchBreakdownDTO
    verification_score: float
    risk_score: float
    evidence_attempt_count: int
    arbiter_decision: ArbiterDecision | None
    admin_decision: AdminDecision | None
    admin_note: str
    decision_reason: str
    round_count: int
    created_at: datetime
    updated_at: datetime
    challenges: list[ChallengePublicDTO]
    handover_plan: HandoverPlanDTO | None
    agent_messages: list[AgentMessageDTO]

    @classmethod
    def from_record(cls, record: NegotiationRecord) -> "NegotiationSessionDTO":
        return cls.model_validate({
            **vars(record.session), "challenges": record.challenges,
            "handover_plan": record.handover_plan, "agent_messages": record.messages,
        })
