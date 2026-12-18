from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agents.coordinator import MultiAgentNegotiationOrchestrator
from app.agents.llm_adapter import cache_key
from app.agents.protocol import NegotiationBlackboard, NegotiationCycleOutcome, NegotiationStateMachine
from app.core.exceptions import AppError
from app.domain.entities import (
    ItemEntity, NegotiationOutcomeEvent, NegotiationRecord, NegotiationSessionEntity, UserEntity, utcnow,
)
from app.domain.enums import EventType, ItemStatus, ItemType, NegotiationState as State
from app.domain.interfaces import (
    IDomainEventBus, IItemRepository, ILLMCacheRepository, ILLMClient, INegotiationRepository,
)
from app.schemas.agent_schema import RespondRequest

EVENTS = {
    State.APPROVED: EventType.ARBITER_APPROVED,
    State.ESCALATED: EventType.ARBITER_ESCALATED,
    State.NEED_EVIDENCE: EventType.EVIDENCE_REQUIRED,
    State.REJECTED: EventType.ARBITER_REJECTED,
    State.COMPLETED: EventType.HANDOVER_COMPLETED,
}


class AgentService:
    def __init__(self, db: Session, negotiations: INegotiationRepository,
                 cache: ILLMCacheRepository, client: ILLMClient, model: str | None) -> None:
        self.db = db
        self.negotiations = negotiations
        self.cache = cache
        self.client = client
        self.model = model

    def health(self) -> None:
        self.db.execute(text("SELECT 1"))

    def metrics(self) -> dict:
        count, decisions = self.negotiations.metrics()
        entries, hits = self.cache.metrics()
        return {"total_negotiations": count, "decision_counts": decisions,
                "llm_cache_entries": entries, "llm_cache_total_hits": hits}

    def extract(self, public_text: str) -> dict:
        if not self.model:
            return self.client.extract_structured_features(public_text)
        key = cache_key(self.model, public_text)
        cached = self.cache.get(key)
        if cached is not None:
            self.db.commit()
            return {**cached, "source": "llm_cache"}
        # Release the connection before waiting on the upstream network.
        self.db.rollback()
        result = self.client.extract_structured_features(public_text)
        if result["source"] == "llm_live":
            self.cache.put(key, self.model, result)
            self.db.commit()
        return result


class NegotiationService:
    def __init__(self, db: Session, items: IItemRepository, negotiations: INegotiationRepository,
                 bus: IDomainEventBus, orchestrator: MultiAgentNegotiationOrchestrator) -> None:
        self.db = db
        self.items = items
        self.repo = negotiations
        self.bus = bus
        self.orchestrator = orchestrator

    @contextmanager
    def _write(self) -> Iterator[None]:
        # Serialize read-modify-write across workers, including both handover confirmations.
        try:
            self.db.execute(text("BEGIN IMMEDIATE"))
            yield
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def _expire(self) -> None:
        cutoff = utcnow() - timedelta(hours=48)
        if not self.repo.expired(cutoff):
            return
        with self._write():
            for record in self.repo.expired(cutoff):
                s = record.session
                state = NegotiationStateMachine.transition(s.state, State.REJECTED)
                expired = replace(s, state=state, decision_reason="超过48小时未作答，已释放物品")
                self.repo.save(replace(record, session=expired, messages=[]))
                self.items.set_status(s.lost_item_id, s.found_item_id, ItemStatus.OPEN)
                self.repo.audit(None, s.id, "NEGOTIATION_EXPIRED")

    def _item(self, item_id: int, kind: ItemType) -> ItemEntity:
        item = self.items.get_by_id(item_id)
        if not item:
            raise AppError(404, "物品不存在")
        if item.item_type != kind:
            raise AppError(400, "物品类型不符合要求")
        return item

    def _record(self, session_id: int) -> NegotiationRecord:
        record = self.repo.get_by_id(session_id)
        if not record:
            raise AppError(404, "会话不存在")
        return record

    def demo_items(self) -> dict:
        self._expire()
        return {f"{kind}_items": [i.to_public_dict() for i in self.items.recent(kind)]
                for kind in ItemType}

    def match_lost_item(self, user: UserEntity, lost_id: int, top_k: int) -> dict:
        self._expire()
        lost = self._item(lost_id, ItemType.LOST)
        found = (item for item in self.items.list_open_items(ItemType.FOUND)
                 if item.owner_id != lost.owner_id)
        matches = self.orchestrator.find_matches(lost, found, top_k)
        self.bus.publish(NegotiationOutcomeEvent(EventType.MATCH_COMPLETED, lost.owner_id,
                                                 lost_item_id=lost.id))
        self.db.commit()
        return {"lost_item": lost.to_public_dict(), "candidates": [
            {"found_item": m.found_item.to_public_dict(), "breakdown": m.breakdown,
             "explanation": m.explanation, "total_score": m.total_score} for m in matches]}

    def start_session(self, user: UserEntity, lost_id: int, found_id: int) -> NegotiationRecord:
        self._expire()
        with self._write():
            lost = self._item(lost_id, ItemType.LOST)
            found = self._item(found_id, ItemType.FOUND)
            if lost.owner_id != user.id and not user.is_admin:
                raise AppError(403, "仅失主可发起认领")
            if lost.owner_id == found.owner_id:
                raise AppError(400, "无法认领自己发布的招领物品")
            self.items.set_status(lost_id, found_id, ItemStatus.NEGOTIATING)
            session = NegotiationSessionEntity(lost_item_id=lost.id, found_item_id=found.id,
                                               seeker_id=lost.owner_id, finder_id=found.owner_id)
            outcome = self.orchestrator.start_negotiation(NegotiationBlackboard(session, lost, found))
            return self.repo.save(NegotiationRecord(outcome.session, outcome.challenges, outcome.messages))

    def submit_response(self, user: UserEntity, session_id: int, request: RespondRequest) -> NegotiationRecord:
        self._expire()
        with self._write():
            record = self._record(session_id)
            s = record.session
            if s.seeker_id != user.id:
                raise AppError(403, "仅认领人本人可作答")
            if s.state not in (State.CHALLENGING, State.NEED_EVIDENCE) or s.evidence_attempt_count >= 3:
                raise AppError(409, "当前会话不允许继续作答")
            answers = {a.challenge_id: a.answer for a in request.answers}
            if len(answers) != len(request.answers) or answers.keys() != {c.id for c in record.challenges}:
                raise AppError(400, "请对本会话每道题各提交一次回答")
            board = NegotiationBlackboard(
                s, self._item(s.lost_item_id, ItemType.LOST), self._item(s.found_item_id, ItemType.FOUND),
                challenges=record.challenges, reputation_score=user.reputation_score,
                prior_rejected_claims=self.repo.prior_rejected_claims(s.seeker_id),
            )
            outcome = self.orchestrator.process_claim_response(
                board, answers, request.seeker_preferences.model_dump())
            return self._persist_decision(user.id, outcome)

    def _persist_decision(self, actor: int, outcome: NegotiationCycleOutcome) -> NegotiationRecord:
        s = outcome.session
        plan = outcome.handover_plan if s.state in (State.APPROVED, State.ESCALATED) else None
        record = self.repo.save(NegotiationRecord(s, outcome.challenges, outcome.messages, plan))
        if s.state in (State.APPROVED, State.REJECTED):
            status = ItemStatus.MATCHED if s.state == State.APPROVED else ItemStatus.OPEN
            self.items.set_status(s.lost_item_id, s.found_item_id, status)
        self._publish(actor, record.session)
        return record

    def _publish(self, actor: int, s: NegotiationSessionEntity) -> None:
        event_type = EVENTS[s.state]
        self.repo.audit(actor, s.id, event_type.value)
        self.bus.publish(NegotiationOutcomeEvent(event_type, s.seeker_id, s.id, s.finder_id,
                                                 s.lost_item_id, s.found_item_id))

    def list_sessions(self, user: UserEntity) -> list[NegotiationRecord]:
        self._expire()
        return self.repo.list_for(None if user.is_admin else user.id)

    def detail(self, user: UserEntity, session_id: int) -> NegotiationRecord:
        self._expire()
        record = self._record(session_id)
        if not user.is_admin and not record.session.participates(user.id):
            raise AppError(403, "仅参与方可查看会话")
        return record

    def confirm_handover(self, user: UserEntity, session_id: int) -> NegotiationRecord:
        with self._write():
            record = self._record(session_id)
            s, plan = record.session, record.handover_plan
            if not s.participates(user.id):
                raise AppError(403, "仅参与方可确认交接")
            if s.state == State.COMPLETED:
                return record
            if s.state != State.APPROVED or not plan:
                raise AppError(409, "当前会话尚未批准交接")
            seeker = user.id == s.seeker_id
            if (plan.seeker_confirmed if seeker else plan.finder_confirmed):
                return record
            confirmed = plan.confirm(seeker)
            if confirmed.is_both_confirmed():
                s = replace(s, state=NegotiationStateMachine.transition(s.state, State.COMPLETED))
                self.items.set_status(s.lost_item_id, s.found_item_id, ItemStatus.CLOSED)
            saved = self.repo.save(replace(record, session=s, handover_plan=confirmed, messages=[]))
            if s.state == State.COMPLETED:
                self._publish(user.id, s)
            return saved
