from dataclasses import dataclass, replace
from statistics import fmean

from app.domain.entities import (
    AgentMessage, HandoverPlanEntity, ItemEntity, VerificationChallengeEntity, utcnow,
)
from app.domain.enums import AgentPerformative as Action, AgentRole
from .base import AbstractAgent
from .llm_adapter import OfflineHeuristicAdapter
from .protocol import NegotiationBlackboard
from .seeker_agent import Preferences, Round, RubinsteinBargainingStrategy, proposal_message


_QUESTIONS = {
    "detail": "请说明物品的独特细节。",
    "mark": "物品上有哪些独特标记？",
    "sticker": "物品上的贴饰有什么特征？",
    "engraving": "请描述物品上的刻字或标记。",
    "lockscreen": "请描述锁屏图案，切勿提供密码。",
    "serial": "请提供物品编号的末几位。",
    "damage": "物品有哪些磨损痕迹？",
    "accessory": "物品附带了哪些配件？",
    "contents": "请描述内部附带物。",
    "color": "请描述物品的配色细节。",
}
_FALLBACK = {
    "book": "请说明书名、封面特征和书中夹带的物品。",
    "keys": "请说明钥匙的数量、形状和挂件特征。",
    "electronics": "请说明设备的型号、外观和配件特征。",
    "bag": "请描述包的外观和内部物品。",
    "card": "请说明卡片类型和外观，切勿提供完整卡号。",
}


@dataclass(frozen=True)
class FinderResult:
    messages: list[AgentMessage]
    challenges: list[VerificationChallengeEntity] | None = None
    offer: HandoverPlanEntity | None = None
    accepted: bool = False


class FinderAgent(AbstractAgent[NegotiationBlackboard, NegotiationBlackboard, FinderResult,
                                NegotiationBlackboard]):
    role = AgentRole.FINDER

    def __init__(self) -> None:
        # The online extraction adapter is never used for verification.
        self.llm_client = OfflineHeuristicAdapter()
        self.strategy = RubinsteinBargainingStrategy()

    @staticmethod
    def passed(score: float) -> bool:
        return score >= .65

    @staticmethod
    def generate(item: ItemEntity, session_id: int) -> list[VerificationChallengeEntity]:
        specs = item.iter_challenge_specs()
        if not specs:
            detail = " ".join(dict.fromkeys(filter(None, (item.color, item.brand, item.title, *item.tags))))
            return [VerificationChallengeEntity(
                id=1, negotiation_id=session_id, feature_key="appearance",
                question=_FALLBACK.get(item.category, "请描述物品外观、磨损或附带物。"),
                _expected_answer_canonical=detail or item.public_summary,
            )]
        return [
            VerificationChallengeEntity(
                id=i, negotiation_id=session_id, feature_key=spec["feature_key"],
                question=_QUESTIONS.get(spec["feature_key"],
                                        f"第 {i} 项，请描述可核对的外观、标记或附带物。"),
                _expected_answer_canonical=spec["expected_answer"],
            )
            for i, spec in enumerate(specs, 1)
        ]

    def evaluate(self, challenge: VerificationChallengeEntity, answer: str,
                 attempt: int) -> VerificationChallengeEntity:
        score = self.llm_client.judge_semantic_similarity(challenge._expected_answer_canonical, answer)
        entry = dict(attempt=attempt, answer=answer, score=score, at=utcnow().isoformat())
        return replace(challenge, seeker_answer=answer, answer_score=score, is_passed=self.passed(score),
                       attempt_history=[*challenge.attempt_history, entry])

    def perceive(self, context: NegotiationBlackboard) -> NegotiationBlackboard:
        if context.session.state not in ("INIT", "BARGAINING", "CHALLENGING", "NEED_EVIDENCE"):
            raise ValueError("当前状态不允许核验或议价")
        return context

    def decide(self, observation: NegotiationBlackboard) -> FinderResult:
        session = observation.session
        if session.state == "BARGAINING":
            return self.bargain(observation)
        if session.state == "INIT":
            questions = self.generate(observation.found_item, session.id)
            message = AgentMessage(
                negotiation_id=session.id, sender_agent=self.agent_id, receiver_agent="SeekerAgent",
                performative=Action.CHALLENGE, summary=f"请回答 {len(questions)} 道物品核验题",
                content={"question_count": len(questions)},
            )
            return FinderResult([message], questions)
        assessed = [
            self.evaluate(c, observation.answers[c.id], session.evidence_attempt_count)
            for c in observation.challenges
        ]
        message = AgentMessage(
            negotiation_id=session.id, sender_agent=self.agent_id, receiver_agent="ArbiterAgent",
            performative=Action.VERIFY, summary="已在本地完成认领回答核验",
            content={"passed_count": sum(c.is_passed for c in assessed)},
        )
        return FinderResult([message], assessed)

    def bargain(self, board: NegotiationBlackboard) -> FinderResult:
        proposal = board.proposals[-1]
        if self.strategy.accepts(proposal):
            return FinderResult([proposal_message(proposal, self.agent_id, Action.ACCEPT,
                                                   "拾得者接受交接方案")], offer=proposal, accepted=True)
        turn = Round(board.session.round_count,
                     Preferences.parse(board.seeker_preferences, board.lost_item.campus_zone),
                     Preferences.parse(board.finder_preferences, board.found_item.campus_zone),
                     board.session.id)
        counter = self.strategy.offer(turn, seeker=False)
        accepted = self.strategy.accepts(counter)
        label = "拾得者提出备选方案"
        if turn.number == 4 and not accepted:
            counter = self.strategy.compromise(turn)
            accepted = min(counter.utility_seeker, counter.utility_finder) >= .45
            label = "第四轮按双方效用乘积推荐交接方案"
        messages = [proposal_message(counter, self.agent_id, Action.COUNTER_PROPOSE, label)]
        if accepted:
            messages.append(proposal_message(counter, "SeekerAgent", Action.ACCEPT, "失主接受备选方案"))
        return FinderResult(messages, offer=counter, accepted=accepted)

    def act(self, decision: FinderResult, context: NegotiationBlackboard) -> NegotiationBlackboard:
        messages = [*context.messages, *decision.messages]
        if decision.offer:
            proposals = context.proposals if context.proposals[-1] == decision.offer else [
                *context.proposals, decision.offer,
            ]
            return replace(context, messages=messages, proposals=proposals,
                           bargain_consensus=decision.accepted,
                           handover_plan=decision.offer if decision.accepted else None)
        challenges = decision.challenges or []
        verification = fmean(c.answer_score or 0. for c in challenges)
        return replace(context, messages=messages, challenges=challenges,
                       session=replace(context.session, verification_score=verification))
