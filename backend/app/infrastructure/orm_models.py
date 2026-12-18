"""SQLite schema shared by all repositories. JSON payloads stay local as TEXT."""

from datetime import UTC, datetime
from typing import Annotated

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    TypeDecorator,
    func,
    text,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class UTCDateTime(TypeDecorator[datetime]):
    """Store naive UTC in SQLite and restore the offset on every read."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None or value.tzinfo is None:
            return value
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return value.replace(tzinfo=UTC) if value is not None else None


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime()}


PrimaryKey = Annotated[int, mapped_column(primary_key=True)]
CreatedAt = Annotated[datetime, mapped_column(server_default=func.current_timestamp())]
UpdatedAt = Annotated[
    datetime,
    mapped_column(server_default=func.current_timestamp(), onupdate=lambda: datetime.now(UTC)),
]
Flag = Annotated[bool, mapped_column(Boolean(create_constraint=True), server_default="0")]
ObjectJSON = Annotated[str, mapped_column(Text, server_default="{}")]
ArrayJSON = Annotated[str, mapped_column(Text, server_default="[]")]
SessionRef = Annotated[int, mapped_column(ForeignKey("negotiations.id", ondelete="CASCADE"))]
OptionalSessionRef = Annotated[
    int, mapped_column(ForeignKey("negotiations.id", ondelete="SET NULL"))
]


class UserORM(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('student', 'admin')"),
        CheckConstraint("reputation_score BETWEEN 0 AND 200"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[PrimaryKey]
    student_no: Mapped[str] = mapped_column(String(32), unique=True)
    email: Mapped[str] = mapped_column(String(128), unique=True)
    username: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), server_default="student")
    reputation_score: Mapped[int] = mapped_column(server_default="100")
    created_at: Mapped[CreatedAt]


_ZONES = (
    "('library','teaching_building_a','teaching_building_b','canteen_1','canteen_2',"
    "'dorm_north','dorm_south','gym','lab_center','security_office')"
)


class ItemORM(Base):
    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint("item_type IN ('lost','found')"),
        CheckConstraint(
            "category IN ('electronics','card','keys','book','bag','accessory','other')"
        ),
        CheckConstraint(f"campus_zone IN {_ZONES}"),
        CheckConstraint("estimated_value >= 0"),
        CheckConstraint("status IN ('open','negotiating','matched','closed')"),
        Index("idx_items_type_status", "item_type", "status"),
        Index("idx_items_category", "category"),
        Index("idx_items_owner", "owner_id"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[PrimaryKey]
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    item_type: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(32))
    color: Mapped[str] = mapped_column(String(32), server_default="")
    brand: Mapped[str] = mapped_column(String(64), server_default="")
    campus_zone: Mapped[str] = mapped_column(String(64))
    event_time: Mapped[datetime]
    estimated_value: Mapped[float] = mapped_column(server_default="0.0")
    public_summary: Mapped[str] = mapped_column(Text)
    tags_json: Mapped[ArrayJSON]
    image_url: Mapped[str | None] = mapped_column(String(255))
    finder_preferences_json: Mapped[ObjectJSON]
    private_features_json: Mapped[ArrayJSON]
    status: Mapped[str] = mapped_column(String(24), server_default="open")
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


_ACTIVE = text("state NOT IN ('REJECTED', 'COMPLETED')")


class NegotiationORM(Base):
    __tablename__ = "negotiations"
    __table_args__ = (
        CheckConstraint("lost_item_id != found_item_id"),
        CheckConstraint("seeker_id != finder_id"),
        CheckConstraint(
            "state IN ('INIT','CHALLENGING','BARGAINING','ARBITRATING','APPROVED',"
            "'NEED_EVIDENCE','REJECTED','ESCALATED','COMPLETED')"
        ),
        CheckConstraint("match_score BETWEEN 0 AND 1"),
        CheckConstraint("verification_score BETWEEN 0 AND 1"),
        CheckConstraint("risk_score BETWEEN 0 AND 1"),
        CheckConstraint("evidence_attempt_count BETWEEN 0 AND 3"),
        CheckConstraint("round_count BETWEEN 0 AND 4"),
        CheckConstraint(
            "arbiter_decision IN ('AUTO_APPROVE','REQUIRE_MORE_EVIDENCE',"
            "'REJECT_SUSPICIOUS','ESCALATE_ADMIN')"
        ),
        CheckConstraint("admin_decision IN ('approve','reject')"),
        Index("idx_neg_seeker", "seeker_id"),
        Index("idx_neg_finder", "finder_id"),
        Index("idx_neg_state", "state"),
        Index("uq_active_lost", "lost_item_id", unique=True, sqlite_where=_ACTIVE),
        Index("uq_active_found", "found_item_id", unique=True, sqlite_where=_ACTIVE),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[PrimaryKey]
    lost_item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    found_item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    seeker_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    finder_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    state: Mapped[str] = mapped_column(String(32))
    match_score: Mapped[float] = mapped_column(server_default="0.0")
    match_breakdown_json: Mapped[ObjectJSON]
    verification_score: Mapped[float] = mapped_column(server_default="0.0")
    risk_score: Mapped[float] = mapped_column(server_default="0.0")
    evidence_attempt_count: Mapped[int] = mapped_column(server_default="0")
    arbiter_decision: Mapped[str | None] = mapped_column(String(32))
    admin_decision: Mapped[str | None] = mapped_column(String(32))
    admin_note: Mapped[str] = mapped_column(Text, server_default="")
    decision_reason: Mapped[str] = mapped_column(Text, server_default="")
    round_count: Mapped[int] = mapped_column(server_default="0")
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]
    challenges: Mapped[list["VerificationChallengeORM"]] = relationship(
        viewonly=True, order_by="VerificationChallengeORM.id"
    )
    messages: Mapped[list["AgentMessageORM"]] = relationship(
        viewonly=True, order_by="AgentMessageORM.id"
    )
    handover_plan: Mapped["HandoverPlanORM | None"] = relationship(viewonly=True)


_AGENTS = "'MatcherAgent','FinderAgent','SeekerAgent','ArbiterAgent','System'"


class AgentMessageORM(Base):
    __tablename__ = "agent_messages"
    __table_args__ = (
        CheckConstraint("round_no >= 0"),
        CheckConstraint(f"sender_agent IN ({_AGENTS})"),
        CheckConstraint(f"receiver_agent IN ({_AGENTS},'Broadcast')"),
        CheckConstraint(
            "performative IN ('PROPOSE','CHALLENGE','RESPOND','COUNTER_PROPOSE',"
            "'VERIFY','ACCEPT','REJECT','ESCALATE')"
        ),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[PrimaryKey]
    negotiation_id: Mapped[SessionRef]
    round_no: Mapped[int] = mapped_column(server_default="0")
    sender_agent: Mapped[str] = mapped_column(String(32))
    receiver_agent: Mapped[str] = mapped_column(String(32))
    performative: Mapped[str] = mapped_column(String(24))
    summary: Mapped[str] = mapped_column(String(255))
    content_json: Mapped[ObjectJSON]
    created_at: Mapped[CreatedAt]


class VerificationChallengeORM(Base):
    __tablename__ = "verification_challenges"
    __table_args__ = (
        CheckConstraint("answer_score BETWEEN 0 AND 1"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[PrimaryKey]
    negotiation_id: Mapped[SessionRef]
    feature_key: Mapped[str] = mapped_column(String(64))
    question: Mapped[str] = mapped_column(Text)
    expected_answer_canonical: Mapped[str] = mapped_column(Text)
    seeker_answer: Mapped[str | None] = mapped_column(Text)
    answer_score: Mapped[float | None]
    is_passed: Mapped[Flag]
    attempt_history_json: Mapped[ArrayJSON]
    created_at: Mapped[CreatedAt]


class HandoverPlanORM(Base):
    __tablename__ = "handover_plans"
    __table_args__ = (
        CheckConstraint(f"meeting_point IN {_ZONES}"),
        CheckConstraint("length(trim(time_slot)) > 0"),
        CheckConstraint("utility_seeker BETWEEN 0 AND 1"),
        CheckConstraint("utility_finder BETWEEN 0 AND 1"),
        CheckConstraint("round_agreed BETWEEN 0 AND 4"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[PrimaryKey]
    negotiation_id: Mapped[SessionRef] = mapped_column(unique=True)
    meeting_point: Mapped[str] = mapped_column(String(64))
    time_slot: Mapped[str] = mapped_column(String(64))
    utility_seeker: Mapped[float]
    utility_finder: Mapped[float]
    round_agreed: Mapped[int]
    finder_confirmed: Mapped[Flag]
    seeker_confirmed: Mapped[Flag]
    updated_at: Mapped[UpdatedAt]


class NotificationORM(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("category IN ('match_found','negotiation_update','escalation','handover')"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[PrimaryKey]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    negotiation_id: Mapped[OptionalSessionRef | None]
    category: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    is_read: Mapped[Flag]
    created_at: Mapped[CreatedAt]


class LLMCacheORM(Base):
    __tablename__ = "llm_cache"
    __table_args__ = (
        CheckConstraint("task_type = 'extract_features'"),
        CheckConstraint("hit_count >= 0"),
    )

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_type: Mapped[str] = mapped_column(String(32))
    model_name: Mapped[str] = mapped_column(String(64))
    response_json: Mapped[str] = mapped_column(Text)
    hit_count: Mapped[int] = mapped_column(server_default="0")
    created_at: Mapped[CreatedAt]


class AuditLogORM(Base):
    __tablename__ = "audit_logs"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[PrimaryKey]
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    negotiation_id: Mapped[OptionalSessionRef | None]
    action: Mapped[str] = mapped_column(String(64))
    detail_json: Mapped[ObjectJSON]
    created_at: Mapped[CreatedAt]
