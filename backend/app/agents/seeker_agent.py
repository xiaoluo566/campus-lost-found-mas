from dataclasses import dataclass, replace
from itertools import product
from typing import Any

from app.domain.entities import AgentMessage, HandoverPlanEntity
from app.domain.enums import AgentPerformative, AgentRole
from .base import AbstractAgent
from .protocol import NegotiationBlackboard
from .scoring import CAMPUS_ZONES, valid_slot


@dataclass(frozen=True)
class Preferences:
    zones: tuple[str, ...]
    slots: tuple[str, ...]

    @classmethod
    def parse(cls, raw: dict[str, Any], zone: str) -> "Preferences":
        zones = tuple(dict.fromkeys(raw.get("preferred_zones") or [zone, "library", "security_office"]))
        slots = tuple(dict.fromkeys(raw.get("preferred_slots") or
                                   ["次日 12:30-13:00", "次日 18:00-18:30"]))
        if any(z not in CAMPUS_ZONES for z in zones) or not all(map(valid_slot, slots)):
            raise ValueError("交接偏好应使用校园安全地标和标准时段")
        return cls(zones, slots)

    @staticmethod
    def rank(value: str, choices: tuple[str, ...]) -> float:
        if value not in choices:
            return .40
        return (1., .85, .70)[min(2, choices.index(value))]

    def utility(self, point: str, slot: str) -> float:
        # An explicit day outside all listed calendar dates means unavailable.
        # Relative slots and other times on a listed day remain negotiable.
        if slot[0].isdigit() and all(s[0].isdigit() and s[:10] != slot[:10] for s in self.slots):
            return 0.
        safety = float(CAMPUS_ZONES[point]["safe_handover_weight"])
        return round(.55 * self.rank(point, self.zones) +
                     .35 * self.rank(slot, self.slots) + .10 * safety, 12)


@dataclass(frozen=True)
class Round:
    number: int
    seeker: Preferences
    finder: Preferences
    negotiation_id: int

    def plan(self, point: str, slot: str) -> HandoverPlanEntity:
        return HandoverPlanEntity(
            negotiation_id=self.negotiation_id, meeting_point=point, time_slot=slot,
            utility_seeker=self.seeker.utility(point, slot),
            utility_finder=self.finder.utility(point, slot), round_agreed=self.number,
        )


class RubinsteinBargainingStrategy:
    @staticmethod
    def offer(turn: Round, seeker: bool) -> HandoverPlanEntity:
        own = turn.seeker if seeker else turn.finder
        options = (turn.plan(p, t) for p, t in product(own.zones, own.slots))
        # Concede one preference rank each round, subject to one's own threshold.
        ranked = sorted(options, key=lambda p: p.utility_seeker if seeker else p.utility_finder,
                        reverse=True)
        acceptable = [p for p in ranked if
                      (p.utility_seeker if seeker else p.utility_finder) >= .82 - .10*(turn.number-1)]
        return acceptable[min(turn.number, len(acceptable)) - 1]

    @staticmethod
    def accepts(plan: HandoverPlanEntity) -> bool:
        threshold = round(.82 - .10 * (plan.round_agreed - 1), 2)
        return min(plan.utility_seeker, plan.utility_finder) >= threshold

    @staticmethod
    def compromise(turn: Round) -> HandoverPlanEntity:
        points = dict.fromkeys((*turn.seeker.zones, *turn.finder.zones))
        slots = dict.fromkeys((*turn.seeker.slots, *turn.finder.slots))
        candidates = (turn.plan(p, t) for p, t in product(points, slots))
        return max(candidates, key=lambda p: p.utility_seeker * p.utility_finder)


def proposal_message(plan: HandoverPlanEntity, sender: str,
                     action: AgentPerformative, summary: str) -> AgentMessage:
    return AgentMessage(
        negotiation_id=plan.negotiation_id, round_no=plan.round_agreed, sender_agent=sender,
        receiver_agent="FinderAgent" if sender == "SeekerAgent" else "SeekerAgent",
        performative=action, summary=summary,
        content=dict(meeting_point=plan.meeting_point, time_slot=plan.time_slot,
                     utility_seeker=plan.utility_seeker, utility_finder=plan.utility_finder),
    )


class SeekerAgent(AbstractAgent[NegotiationBlackboard, Round, HandoverPlanEntity, NegotiationBlackboard]):
    role = AgentRole.SEEKER

    def __init__(self, strategy: RubinsteinBargainingStrategy | None = None) -> None:
        self.strategy = strategy or RubinsteinBargainingStrategy()

    def perceive(self, context: NegotiationBlackboard) -> Round:
        return Round(context.session.round_count,
                     Preferences.parse(context.seeker_preferences, context.lost_item.campus_zone),
                     Preferences.parse(context.finder_preferences, context.found_item.campus_zone),
                     context.session.id)

    def decide(self, observation: Round) -> HandoverPlanEntity:
        return self.strategy.offer(observation, seeker=True)

    def act(self, decision: HandoverPlanEntity, context: NegotiationBlackboard) -> NegotiationBlackboard:
        message = proposal_message(decision, self.agent_id, AgentPerformative.PROPOSE,
                                   "失主代理提出交接方案")
        return replace(context, proposals=[*context.proposals, decision],
                       messages=[*context.messages, message])
