from enum import StrEnum


class UserRole(StrEnum):
    STUDENT = "student"
    ADMIN = "admin"


class ItemCategory(StrEnum):
    ELECTRONICS = "electronics"
    CARD = "card"
    KEYS = "keys"
    BOOK = "book"
    BAG = "bag"
    ACCESSORY = "accessory"
    OTHER = "other"


class ItemType(StrEnum):
    LOST = "lost"
    FOUND = "found"


class ItemStatus(StrEnum):
    OPEN = "open"
    NEGOTIATING = "negotiating"
    MATCHED = "matched"
    CLOSED = "closed"


class NegotiationState(StrEnum):
    INIT = "INIT"
    CHALLENGING = "CHALLENGING"
    BARGAINING = "BARGAINING"
    ARBITRATING = "ARBITRATING"
    APPROVED = "APPROVED"
    NEED_EVIDENCE = "NEED_EVIDENCE"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"
    COMPLETED = "COMPLETED"


class ArbiterDecision(StrEnum):
    AUTO_APPROVE = "AUTO_APPROVE"
    REQUIRE_MORE_EVIDENCE = "REQUIRE_MORE_EVIDENCE"
    REJECT_SUSPICIOUS = "REJECT_SUSPICIOUS"
    ESCALATE_ADMIN = "ESCALATE_ADMIN"


class AdminDecision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class AgentRole(StrEnum):
    MATCHER = "MatcherAgent"
    FINDER = "FinderAgent"
    SEEKER = "SeekerAgent"
    ARBITER = "ArbiterAgent"


class AgentPerformative(StrEnum):
    PROPOSE = "PROPOSE"
    CHALLENGE = "CHALLENGE"
    RESPOND = "RESPOND"
    COUNTER_PROPOSE = "COUNTER_PROPOSE"
    VERIFY = "VERIFY"
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    ESCALATE = "ESCALATE"


class EventType(StrEnum):
    MATCH_COMPLETED = "MATCH_COMPLETED"
    EVIDENCE_REQUIRED = "EVIDENCE_REQUIRED"
    ARBITER_APPROVED = "ARBITER_APPROVED"
    ARBITER_ESCALATED = "ARBITER_ESCALATED"
    ARBITER_REJECTED = "ARBITER_REJECTED"
    ADMIN_RESOLVED = "ADMIN_RESOLVED"
    HANDOVER_COMPLETED = "HANDOVER_COMPLETED"
