from dataclasses import dataclass
from collections.abc import Iterable

from app.domain.entities import ItemEntity
from app.domain.enums import AgentRole
from .base import AbstractAgent
from .protocol import NegotiationBlackboard
from .scoring import HybridMatchingEngine, MatchCandidate


@dataclass(frozen=True)
class MatchRequest:
    lost_item: ItemEntity
    found_items: Iterable[ItemEntity]
    top_k: int


class MatcherAgent(AbstractAgent[NegotiationBlackboard, MatchRequest, list[MatchCandidate], list[MatchCandidate]]):
    role = AgentRole.MATCHER

    def __init__(self, engine: HybridMatchingEngine | None = None) -> None:
        self.engine = engine or HybridMatchingEngine()

    def perceive(self, context: NegotiationBlackboard) -> MatchRequest:
        if context.lost_item.item_type != "lost" or context.top_k < 1:
            raise ValueError("匹配需要寻物记录与正整数候选数量")
        items = (item for item in context.found_items
                 if item.status == "open" and item.item_type == "found")
        return MatchRequest(context.lost_item, items, context.top_k)

    def decide(self, observation: MatchRequest) -> list[MatchCandidate]:
        return [self.engine.score(observation.lost_item, item)
                for item in observation.found_items]

    def act(self, decision: list[MatchCandidate], context: NegotiationBlackboard) -> list[MatchCandidate]:
        def order(match: MatchCandidate) -> tuple[float, float, int]:
            return -match.total_score, -match.breakdown["text_score"], match.found_item.id

        return sorted(decision, key=order)[:context.top_k]
