"""Load an aggregate in batches and append only the current cycle's messages."""

import json
from datetime import UTC, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session, selectinload

from app.domain.entities import (
    AgentMessage,
    HandoverPlanEntity,
    NegotiationRecord,
    NegotiationSessionEntity,
    VerificationChallengeEntity,
)
from app.domain.enums import AdminDecision, AgentPerformative, ArbiterDecision, NegotiationState
from app.domain.interfaces import INegotiationRepository
from app.infrastructure.orm_models import (
    AgentMessageORM,
    AuditLogORM,
    HandoverPlanORM,
    NegotiationORM,
    VerificationChallengeORM,
)


def _json(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, allow_nan=False)


def _challenge(row: VerificationChallengeORM) -> VerificationChallengeEntity:
    return VerificationChallengeEntity(
        id=row.id,
        negotiation_id=row.negotiation_id,
        feature_key=row.feature_key,
        question=row.question,
        _expected_answer_canonical=row.expected_answer_canonical,
        seeker_answer=row.seeker_answer,
        answer_score=row.answer_score,
        is_passed=row.is_passed,
        attempt_history=json.loads(row.attempt_history_json),
        created_at=row.created_at,
    )


def _message(row: AgentMessageORM) -> AgentMessage:
    return AgentMessage(
        id=row.id,
        negotiation_id=row.negotiation_id,
        round_no=row.round_no,
        sender_agent=row.sender_agent,
        receiver_agent=row.receiver_agent,
        performative=AgentPerformative(row.performative),
        summary=row.summary,
        content=json.loads(row.content_json),
        created_at=row.created_at,
    )


def _plan(row: HandoverPlanORM) -> HandoverPlanEntity:
    return HandoverPlanEntity(
        id=row.id,
        negotiation_id=row.negotiation_id,
        meeting_point=row.meeting_point,
        time_slot=row.time_slot,
        utility_seeker=row.utility_seeker,
        utility_finder=row.utility_finder,
        round_agreed=row.round_agreed,
        finder_confirmed=row.finder_confirmed,
        seeker_confirmed=row.seeker_confirmed,
        updated_at=row.updated_at,
    )


def _record(row: NegotiationORM) -> NegotiationRecord:
    session = NegotiationSessionEntity(
        id=row.id,
        lost_item_id=row.lost_item_id,
        found_item_id=row.found_item_id,
        seeker_id=row.seeker_id,
        finder_id=row.finder_id,
        state=NegotiationState(row.state),
        match_score=row.match_score,
        match_breakdown=json.loads(row.match_breakdown_json),
        verification_score=row.verification_score,
        risk_score=row.risk_score,
        evidence_attempt_count=row.evidence_attempt_count,
        arbiter_decision=ArbiterDecision(row.arbiter_decision) if row.arbiter_decision else None,
        admin_decision=AdminDecision(row.admin_decision) if row.admin_decision else None,
        admin_note=row.admin_note,
        decision_reason=row.decision_reason,
        round_count=row.round_count,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
    return NegotiationRecord(
        session=session,
        challenges=[_challenge(item) for item in row.challenges],
        messages=[_message(item) for item in row.messages],
        handover_plan=_plan(row.handover_plan) if row.handover_plan else None,
    )


_RECORDS = (
    select(NegotiationORM)
    .options(
        selectinload(NegotiationORM.challenges),
        selectinload(NegotiationORM.messages),
        selectinload(NegotiationORM.handover_plan),
    )
    .execution_options(populate_existing=True)
    .order_by(NegotiationORM.updated_at.desc(), NegotiationORM.id.desc())
)


class NegotiationRepository(INegotiationRepository):
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, session_id: int) -> NegotiationRecord | None:
        row = self.db.scalar(_RECORDS.where(NegotiationORM.id == session_id))
        return _record(row) if row else None

    def list_for(self, user_id: int | None) -> list[NegotiationRecord]:
        query = _RECORDS
        if user_id is not None:
            query = query.where(
                or_(NegotiationORM.seeker_id == user_id, NegotiationORM.finder_id == user_id)
            )
        return [_record(row) for row in self.db.scalars(query)]

    def expired(self, before: datetime) -> list[NegotiationRecord]:
        query = _RECORDS.where(
            NegotiationORM.state.in_(
                (NegotiationState.CHALLENGING, NegotiationState.NEED_EVIDENCE)
            ),
            NegotiationORM.updated_at < before,
        )
        return [_record(row) for row in self.db.scalars(query)]

    def prior_rejected_claims(self, seeker_id: int) -> int:
        query = select(func.count()).select_from(NegotiationORM).where(
            NegotiationORM.seeker_id == seeker_id,
            NegotiationORM.state == NegotiationState.REJECTED,
            or_(
                NegotiationORM.arbiter_decision == ArbiterDecision.REJECT_SUSPICIOUS,
                NegotiationORM.admin_decision == "reject",
            ),
        )
        return self.db.scalar(query) or 0

    def metrics(self) -> tuple[int, dict[str, int]]:
        query = select(NegotiationORM.arbiter_decision, func.count()).group_by(
            NegotiationORM.arbiter_decision
        )
        counts = {decision: n for decision, n in self.db.execute(query)}
        return sum(counts.values()), {k: v for k, v in counts.items() if k is not None}

    def audit(self, actor_id: int | None, negotiation_id: int, action: str) -> None:
        self.db.add(AuditLogORM(actor_id=actor_id, negotiation_id=negotiation_id, action=action))

    def save(self, record: NegotiationRecord) -> NegotiationRecord:
        key = self._save_session(record.session)
        for challenge in record.challenges:
            self._save_challenge(key, challenge, new=not record.session.id)
        if record.handover_plan:
            self._save_plan(key, record.handover_plan)
        self.db.add_all(
            AgentMessageORM(
                negotiation_id=key,
                round_no=m.round_no,
                sender_agent=m.sender_agent,
                receiver_agent=m.receiver_agent,
                performative=m.performative,
                summary=m.summary,
                content_json=_json(m.content),
                created_at=m.created_at,
            )
            for m in record.messages
            if not m.id
        )
        self.db.flush()
        saved = self.get_by_id(key)
        if saved is None:
            raise RuntimeError("Negotiation disappeared while saving")
        return saved

    def _save_session(self, session: NegotiationSessionEntity) -> int:
        values = dict(
            state=session.state,
            match_score=session.match_score,
            match_breakdown_json=_json(session.match_breakdown),
            verification_score=session.verification_score,
            risk_score=session.risk_score,
            evidence_attempt_count=session.evidence_attempt_count,
            arbiter_decision=session.arbiter_decision,
            admin_decision=session.admin_decision,
            admin_note=session.admin_note,
            decision_reason=session.decision_reason,
            round_count=session.round_count,
            updated_at=datetime.now(UTC),
        )
        if session.id:
            self.db.execute(
                update(NegotiationORM).where(NegotiationORM.id == session.id).values(**values)
            )
            return session.id
        row = NegotiationORM(
            lost_item_id=session.lost_item_id,
            found_item_id=session.found_item_id,
            seeker_id=session.seeker_id,
            finder_id=session.finder_id,
            **values,
        )
        self.db.add(row)
        self.db.flush()
        return row.id

    def _save_challenge(self, key: int, c: VerificationChallengeEntity, *, new: bool) -> None:
        values = dict(
            seeker_answer=c.seeker_answer,
            answer_score=c.answer_score,
            is_passed=c.is_passed,
            attempt_history_json=_json(c.attempt_history),
        )
        if new:
            self.db.add(
                VerificationChallengeORM(
                    negotiation_id=key,
                    feature_key=c.feature_key,
                    question=c.question,
                    expected_answer_canonical=c._expected_answer_canonical,
                    **values,
                )
            )
            return
        statement = (
            update(VerificationChallengeORM)
            .where(
                VerificationChallengeORM.id == c.id,
                VerificationChallengeORM.negotiation_id == key,
            )
            .values(**values)
            .returning(VerificationChallengeORM.id)
        )
        if self.db.scalar(statement) is None:
            raise ValueError("Challenge does not belong to this negotiation")

    def _save_plan(self, key: int, plan: HandoverPlanEntity) -> None:
        values = dict(
            meeting_point=plan.meeting_point,
            time_slot=plan.time_slot,
            utility_seeker=plan.utility_seeker,
            utility_finder=plan.utility_finder,
            round_agreed=plan.round_agreed,
            finder_confirmed=plan.finder_confirmed,
            seeker_confirmed=plan.seeker_confirmed,
        )
        statement = insert(HandoverPlanORM).values(negotiation_id=key, **values)
        self.db.execute(
            statement.on_conflict_do_update(
                index_elements=[HandoverPlanORM.negotiation_id],
                set_={**values, "updated_at": datetime.now(UTC)},
            )
        )
