"""Value objects exchanged during one in-memory negotiation cycle."""
from dataclasses import dataclass, field, replace
from typing import Any

from app.domain.entities import (
    AgentMessage, HandoverPlanEntity, ItemEntity, NegotiationSessionEntity,
    VerificationChallengeEntity, NegotiationRecord, utcnow,
)
from app.domain.enums import AdminDecision, ArbiterDecision, NegotiationState


class NegotiationStateMachine:
    edges = {
        "INIT": ("CHALLENGING",),
        "CHALLENGING": ("BARGAINING", "ARBITRATING", "REJECTED"),
        "NEED_EVIDENCE": ("BARGAINING", "ARBITRATING", "REJECTED"),
        "BARGAINING": ("ARBITRATING",),
        "ARBITRATING": ("APPROVED", "NEED_EVIDENCE", "REJECTED", "ESCALATED"),
        "ESCALATED": ("APPROVED", "REJECTED"),
        "APPROVED": ("COMPLETED",),
        "COMPLETED": (),
        "REJECTED": (),
    }

    @classmethod
    def transition(
        cls, current: str, target: str, plan: HandoverPlanEntity | None = None,
    ) -> NegotiationState:
        if target not in cls.edges.get(current, ()):
            raise ValueError("会话状态不允许该操作")
        if target == "APPROVED" and (not plan or not plan.is_valid()):
            raise ValueError("批准前必须确定安全交接地点与时段")
        return NegotiationState(target)

    @classmethod
    def approve_escalation(
        cls, record: NegotiationRecord, supplied: HandoverPlanEntity | None = None,
    ) -> NegotiationRecord:
        """Prepare an approved aggregate for the future administrator service."""
        plan = record.handover_plan
        if not plan or not plan.is_valid():
            plan = supplied or HandoverPlanEntity.admin_default()
        state = cls.transition(record.session.state, NegotiationState.APPROVED, plan)
        session = replace(record.session, state=state, admin_decision=AdminDecision.APPROVE,
                          updated_at=utcnow())
        return replace(record, session=session, handover_plan=plan)


@dataclass(frozen=True)
class NegotiationBlackboard:
    session: NegotiationSessionEntity
    lost_item: ItemEntity
    found_item: ItemEntity
    challenges: list[VerificationChallengeEntity] = field(default_factory=list, repr=False)
    reputation_score: int = 100
    prior_rejected_claims: int = 0
    seeker_preferences: dict[str, Any] = field(default_factory=dict)
    finder_preferences: dict[str, Any] = field(default_factory=dict)
    answers: dict[int, str] = field(default_factory=dict, repr=False)
    proposals: list[HandoverPlanEntity] = field(default_factory=list)
    messages: list[AgentMessage] = field(default_factory=list)
    bargain_consensus: bool = False
    handover_plan: HandoverPlanEntity | None = None
    outcome_decision: ArbiterDecision | None = None
    found_items: tuple[ItemEntity, ...] = ()
    top_k: int = 5


@dataclass(frozen=True)
class NegotiationCycleOutcome:
    session: NegotiationSessionEntity
    challenges: list[VerificationChallengeEntity]
    messages: list[AgentMessage]
    handover_plan: HandoverPlanEntity | None
