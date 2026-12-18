import re
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time

from .enums import (
    AdminDecision, AgentPerformative, ArbiterDecision, EventType, ItemCategory,
    ItemStatus, ItemType, NegotiationState, UserRole,
)


_ZONES = (
    ("library", "中心图书馆一楼服务台", .50, .55, 1.00),
    ("teaching_building_a", "教学楼 A 座大厅", .35, .50, .92),
    ("teaching_building_b", "教学楼 B 座门厅", .42, .42, .90),
    ("canteen_1", "第一食堂门口公告栏", .65, .60, .95),
    ("canteen_2", "第二食堂生活服务站", .72, .48, .92),
    ("dorm_north", "北区宿舍值班室", .25, .80, .88),
    ("dorm_south", "南区宿舍楼下驿站", .78, .25, .88),
    ("gym", "体育馆南门前台", .20, .30, .85),
    ("lab_center", "实验实训中心一楼大厅", .55, .32, .90),
    ("security_office", "校园保卫处失物招领处", .50, .50, 1.00),
)
CAMPUS_ZONES = {
    code: dict(code=code, name=name, x=x, y=y, safe_handover_weight=weight)
    for code, name, x, y, weight in _ZONES
}

def valid_slot(slot: str) -> bool:
    parsed = re.fullmatch(
        r"([0-9]{4}-[0-9]{2}-[0-9]{2}|今日|今天|明日|明天|次日|工作日|周[一二三四五六日]) "
        r"([0-9]{2}:[0-9]{2})-([0-9]{2}:[0-9]{2})", slot,
    )
    if not parsed:
        return False
    day, start, end = parsed.groups()
    try:
        if day[0].isdigit():
            date.fromisoformat(day)
        return time.fromisoformat(start) < time.fromisoformat(end)
    except ValueError:
        return False


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class UserEntity:
    id: int = 0
    student_no: str = ""
    email: str = ""
    username: str = ""
    password_hash: str = field(default="", repr=False)
    role: UserRole = UserRole.STUDENT
    reputation_score: int = 100
    created_at: datetime = field(default_factory=utcnow)

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN


@dataclass(frozen=True)
class ItemEntity:
    id: int = 0
    owner_id: int = 0
    item_type: ItemType = ItemType.LOST
    title: str = ""
    category: ItemCategory = ItemCategory.OTHER
    color: str = ""
    brand: str = ""
    campus_zone: str = "library"
    event_time: datetime = field(default_factory=utcnow)
    estimated_value: float = 0
    public_summary: str = ""
    tags: list[str] = field(default_factory=list)
    image_url: str | None = None
    finder_preferences: dict = field(default_factory=dict)
    _private_features: list[dict] = field(default_factory=list, repr=False)
    status: ItemStatus = ItemStatus.OPEN
    created_at: datetime = field(default_factory=utcnow)
    updated_at: datetime = field(default_factory=utcnow)

    def iter_challenge_specs(self) -> list[dict]:
        return deepcopy(self._private_features[:3])

    def to_public_dict(self) -> dict:
        fields = ("id", "owner_id", "item_type", "title", "category", "color", "brand",
                  "campus_zone", "event_time", "estimated_value", "public_summary",
                  "tags", "image_url", "status", "created_at", "updated_at")
        prefs = self.finder_preferences or {}
        return {
            **{key: deepcopy(getattr(self, key)) for key in fields},
            "finder_preferences": {key: list(prefs.get(key, []))
                                   for key in ("preferred_zones", "preferred_slots")},
            "private_feature_count": int(bool(self._private_features)),
        }


@dataclass(frozen=True)
class NegotiationSessionEntity:
    id: int = 0
    lost_item_id: int = 0
    found_item_id: int = 0
    seeker_id: int = 0
    finder_id: int = 0
    state: NegotiationState = NegotiationState.INIT
    match_score: float = 0
    match_breakdown: dict = field(default_factory=dict)
    verification_score: float = 0
    risk_score: float = 0
    evidence_attempt_count: int = 0
    arbiter_decision: ArbiterDecision | None = None
    admin_decision: AdminDecision | None = None
    admin_note: str = ""
    decision_reason: str = ""
    round_count: int = 0
    created_at: datetime = field(default_factory=utcnow)
    updated_at: datetime = field(default_factory=utcnow)

    def participates(self, user_id: int) -> bool:
        return user_id in (self.seeker_id, self.finder_id)


@dataclass(frozen=True)
class VerificationChallengeEntity:
    id: int = 0
    negotiation_id: int = 0
    feature_key: str = ""
    question: str = ""
    _expected_answer_canonical: str = field(default="", repr=False)
    seeker_answer: str | None = field(default=None, repr=False)
    answer_score: float | None = None
    is_passed: bool = False
    attempt_history: list[dict] = field(default_factory=list, repr=False)
    created_at: datetime = field(default_factory=utcnow)


@dataclass(frozen=True)
class HandoverPlanEntity:
    id: int = 0
    negotiation_id: int = 0
    meeting_point: str = ""
    time_slot: str = ""
    utility_seeker: float = 0
    utility_finder: float = 0
    round_agreed: int = 0
    finder_confirmed: bool = False
    seeker_confirmed: bool = False
    updated_at: datetime = field(default_factory=utcnow)

    def is_both_confirmed(self) -> bool:
        return self.finder_confirmed and self.seeker_confirmed

    def is_valid(self) -> bool:
        return (self.meeting_point in CAMPUS_ZONES and valid_slot(self.time_slot)
                and 0 <= self.utility_finder <= 1 and 0 <= self.utility_seeker <= 1
                and 0 <= self.round_agreed <= 4)

    def confirm(self, seeker: bool) -> "HandoverPlanEntity":
        return replace(self, seeker_confirmed=self.seeker_confirmed or seeker,
                       finder_confirmed=self.finder_confirmed or not seeker, updated_at=utcnow())

    @classmethod
    def admin_default(cls) -> "HandoverPlanEntity":
        return cls(meeting_point="security_office", time_slot="工作日 12:30-13:00")


@dataclass(frozen=True)
class AgentMessage:
    id: int = 0
    negotiation_id: int = 0
    round_no: int = 0
    sender_agent: str = "System"
    receiver_agent: str = "Broadcast"
    performative: AgentPerformative = AgentPerformative.PROPOSE
    summary: str = ""
    content: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=utcnow)


@dataclass(frozen=True)
class NegotiationRecord:
    session: NegotiationSessionEntity
    challenges: list[VerificationChallengeEntity] = field(default_factory=list)
    messages: list[AgentMessage] = field(default_factory=list)
    handover_plan: HandoverPlanEntity | None = None

    def __post_init__(self) -> None:
        if self.session.state in (NegotiationState.APPROVED, NegotiationState.COMPLETED):
            plan = self.handover_plan
            if not plan or not plan.is_valid():
                raise ValueError("批准会话必须包含交接方案")
            if self.session.state == NegotiationState.COMPLETED and not plan.is_both_confirmed():
                raise ValueError("双方确认后才能完成交接")


@dataclass(frozen=True)
class NegotiationOutcomeEvent:
    event_type: EventType
    seeker_id: int
    negotiation_id: int | None = None
    finder_id: int | None = None
    lost_item_id: int | None = None
    found_item_id: int | None = None
