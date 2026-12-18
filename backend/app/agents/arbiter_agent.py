from dataclasses import dataclass, replace

from app.domain.entities import AgentMessage
from app.domain.enums import AgentPerformative, AgentRole, ArbiterDecision
from .base import AbstractAgent
from .protocol import NegotiationBlackboard

D = ArbiterDecision


class RiskScoringPolicy:
    @staticmethod
    def score(verification_score: float, effective_value: float, reputation_score: int,
              prior_rejected_claims: int, evidence_attempt_count: int) -> float:
        value = .70 if effective_value >= 500 else .25 if effective_value >= 200 else 0.
        reputation = max(0., (100 - reputation_score) / 100)
        history = min(1., (prior_rejected_claims + max(0, evidence_attempt_count - 1)) / 3)
        risk = .45 * (1 - verification_score) + .2 * value + .2 * reputation + .15 * history
        return min(1., max(0., round(risk, 12)))


@dataclass(frozen=True)
class Evidence:
    verification: float
    risk: float
    value: float
    attempts: int
    consensus: bool


@dataclass(frozen=True)
class Verdict:
    decision: ArbiterDecision
    reason: str
    risk: float


class ArbiterAgent(AbstractAgent[NegotiationBlackboard, Evidence, Verdict, NegotiationBlackboard]):
    role = AgentRole.ARBITER
    actions = {
        D.REJECT_SUSPICIOUS: AgentPerformative.REJECT,
        D.ESCALATE_ADMIN: AgentPerformative.ESCALATE,
        D.REQUIRE_MORE_EVIDENCE: AgentPerformative.CHALLENGE,
        D.AUTO_APPROVE: AgentPerformative.ACCEPT,
    }

    def __init__(self, risk_policy: RiskScoringPolicy | None = None) -> None:
        self.risk_policy = risk_policy or RiskScoringPolicy()

    def perceive(self, context: NegotiationBlackboard) -> Evidence:
        session = context.session
        value = max(context.lost_item.estimated_value, context.found_item.estimated_value)
        risk = self.risk_policy.score(
            session.verification_score, value, context.reputation_score,
            context.prior_rejected_claims, session.evidence_attempt_count,
        )
        return Evidence(session.verification_score, risk, value, session.evidence_attempt_count,
                        context.bargain_consensus)

    @staticmethod
    def adjudicate(verification_score: float, risk_score: float, effective_value: float,
                   evidence_attempt_count: int, bargain_consensus: bool) -> ArbiterDecision:
        if (verification_score < .45 or risk_score >= .75
                or (evidence_attempt_count >= 3 and verification_score < .72)):
            return D.REJECT_SUSPICIOUS
        if effective_value >= 500:
            return D.ESCALATE_ADMIN
        if risk_score >= .35 and verification_score >= .55:
            return D.ESCALATE_ADMIN
        if verification_score < .72:
            return D.REQUIRE_MORE_EVIDENCE
        if not bargain_consensus:
            return D.ESCALATE_ADMIN
        return D.AUTO_APPROVE

    def decide(self, observation: Evidence) -> Verdict:
        e = observation
        decision = self.adjudicate(e.verification, e.risk, e.value, e.attempts, e.consensus)
        escalation = ("高价值物品需人工复核" if e.value >= 500 else
                      "风险分达到人工复核线" if e.risk >= .35 else "交接时间地点需人工协调")
        reasons = {
            D.REJECT_SUSPICIOUS: "核验未通过或认领风险过高，已驳回申请",
            D.REQUIRE_MORE_EVIDENCE: "核验信息不足，请补充作答",
            D.ESCALATE_ADMIN: escalation,
            D.AUTO_APPROVE: "核验通过且双方已达成交接协议",
        }
        return Verdict(decision, reasons[decision], e.risk)

    def act(self, decision: Verdict, context: NegotiationBlackboard) -> NegotiationBlackboard:
        result = decision.decision
        session = replace(context.session, risk_score=decision.risk, arbiter_decision=result,
                          decision_reason=decision.reason)
        supplement = result == D.REQUIRE_MORE_EVIDENCE
        message = AgentMessage(
            negotiation_id=session.id, sender_agent=self.agent_id, round_no=session.round_count,
            receiver_agent="SeekerAgent" if supplement else "Broadcast",
            performative=self.actions[result], summary=decision.reason,
            content={"action": "require_more_evidence",
                     "remaining_attempts": 3 - session.evidence_attempt_count} if supplement
            else {"decision": result, "risk_score": decision.risk},
        )
        return replace(context, session=session, outcome_decision=result,
                       messages=[*context.messages, message])
