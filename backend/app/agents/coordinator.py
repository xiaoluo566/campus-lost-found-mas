"""Orchestration only. A cycle produces new records for the application transaction."""
from collections.abc import Iterable
from dataclasses import replace
from typing import Any

from app.domain.entities import AgentMessage, ItemEntity, NegotiationSessionEntity, utcnow
from app.domain.enums import AgentPerformative, ArbiterDecision, NegotiationState
from .arbiter_agent import ArbiterAgent
from .finder_agent import FinderAgent
from .matcher_agent import MatcherAgent
from .protocol import NegotiationBlackboard, NegotiationCycleOutcome, NegotiationStateMachine
from .scoring import MatchCandidate
from .seeker_agent import SeekerAgent


class MultiAgentNegotiationOrchestrator:
    targets = {
        ArbiterDecision.AUTO_APPROVE: NegotiationState.APPROVED,
        ArbiterDecision.REQUIRE_MORE_EVIDENCE: NegotiationState.NEED_EVIDENCE,
        ArbiterDecision.ESCALATE_ADMIN: NegotiationState.ESCALATED,
        ArbiterDecision.REJECT_SUSPICIOUS: NegotiationState.REJECTED,
    }

    def __init__(self) -> None:
        self.matcher = MatcherAgent()
        self.finder = FinderAgent()
        self.seeker = SeekerAgent()
        self.arbiter = ArbiterAgent()
        self.state_machine = NegotiationStateMachine()

    def find_matches(self, lost_item: ItemEntity, found_items: Iterable[ItemEntity],
                     top_k: int = 5) -> list[MatchCandidate]:
        public = tuple(replace(item, _private_features=[]) for item in found_items)
        board = NegotiationBlackboard(
            NegotiationSessionEntity(), replace(lost_item, _private_features=[]),
            public[0] if public else ItemEntity(), found_items=public, top_k=top_k,
        )
        return self.matcher.run_cycle(board)

    def _move(self, board: NegotiationBlackboard, target: str) -> NegotiationBlackboard:
        state = self.state_machine.transition(board.session.state, target, board.handover_plan)
        return replace(board, session=replace(board.session, state=state, updated_at=utcnow()))

    @staticmethod
    def _outcome(board: NegotiationBlackboard) -> NegotiationCycleOutcome:
        plan = board.handover_plan if board.session.state in ("APPROVED", "ESCALATED") else None
        return NegotiationCycleOutcome(board.session, board.challenges, board.messages, plan)

    def start_negotiation(self, blackboard: NegotiationBlackboard) -> NegotiationCycleOutcome:
        matches = self.find_matches(blackboard.lost_item, [blackboard.found_item], 1)
        if not matches or blackboard.session.state != "INIT":
            raise ValueError("发起协商需要初始会话和有效招领记录")
        match = matches[0]
        session = replace(blackboard.session, match_score=match.total_score,
                          match_breakdown=match.breakdown)
        message = AgentMessage(
            negotiation_id=session.id, sender_agent=self.matcher.agent_id,
            receiver_agent=self.finder.agent_id, performative=AgentPerformative.PROPOSE,
            summary=match.explanation, content={"match_score": match.total_score},
        )
        generated = self.finder.run_cycle(replace(blackboard, session=session, messages=[message]))
        return self._outcome(self._move(generated, "CHALLENGING"))

    def _bargain(self, board: NegotiationBlackboard) -> NegotiationBlackboard:
        board = self._move(board, "BARGAINING")
        for number in range(1, 5):
            session = replace(board.session, round_count=number)
            public = replace(board, session=session, challenges=[], answers={},
                             lost_item=replace(board.lost_item, _private_features=[]),
                             found_item=replace(board.found_item, _private_features=[]))
            proposed = self.seeker.run_cycle(public)
            board = self.finder.run_cycle(replace(board, session=session,
                                                  proposals=proposed.proposals,
                                                  messages=proposed.messages))
            if board.bargain_consensus:
                break
        return board

    def process_claim_response(
        self, blackboard: NegotiationBlackboard, answers: dict[int, str],
        seeker_prefs: dict[str, Any] | None = None,
    ) -> NegotiationCycleOutcome:
        current = blackboard.session
        if current.state not in ("CHALLENGING", "NEED_EVIDENCE") or current.evidence_attempt_count >= 3:
            raise ValueError("当前会话不允许继续作答")
        ids = {c.id for c in blackboard.challenges}
        if not answers or answers.keys() != ids or not all(a.strip() for a in answers.values()):
            raise ValueError("核验题目或答案无效")
        session = replace(current, evidence_attempt_count=current.evidence_attempt_count + 1,
                          round_count=0)
        response = AgentMessage(
            negotiation_id=session.id, sender_agent=self.seeker.agent_id,
            receiver_agent=self.finder.agent_id, performative=AgentPerformative.RESPOND,
            summary="认领人已提交回答", content={"attempt": session.evidence_attempt_count},
        )
        board = replace(
            blackboard, session=session, answers=dict(answers), messages=[response],
            proposals=[], handover_plan=None, bargain_consensus=False,
            seeker_preferences=seeker_prefs or blackboard.seeker_preferences,
            finder_preferences=blackboard.found_item.finder_preferences or {},
        )
        verified = self.finder.run_cycle(board)
        ready = self._bargain(verified) if verified.session.verification_score >= .45 else verified
        ruled = self.arbiter.run_cycle(self._move(ready, "ARBITRATING"))
        if ruled.outcome_decision is None:
            raise ValueError("缺少仲裁结果")
        return self._outcome(self._move(ruled, self.targets[ruled.outcome_decision]))
