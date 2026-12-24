import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.agents.protocol import NegotiationStateMachine
from app.agents.scoring import CAMPUS_ZONES, valid_slot
from app.core.exceptions import AppError
from app.domain.entities import HandoverPlanEntity, NegotiationRecord, UserEntity
from app.domain.enums import AdminDecision, ItemStatus, NegotiationState
from app.infrastructure.orm_models import AuditLogORM, NegotiationORM
from app.infrastructure.repositories.item_read_repo import ItemReadRepository
from app.infrastructure.repositories.negotiation_repo import NegotiationRepository
from app.schemas.admin_schema import AdminDecisionRequest
from app.schemas.agent_schema import NegotiationSessionDTO


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.negotiations = NegotiationRepository(db)
        self.items = ItemReadRepository(db)

    @contextmanager
    def _write(self) -> Iterator[None]:
        try:
            self.db.execute(text("BEGIN IMMEDIATE"))
            yield
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    @staticmethod
    def _require_admin(user: UserEntity) -> None:
        if not user.is_admin:
            raise AppError(403, "仅管理员可执行升级复核")

    def list_escalations(self, user: UserEntity) -> list[NegotiationSessionDTO]:
        self._require_admin(user)
        rows = self.db.scalars(
            select(NegotiationORM)
            .where(NegotiationORM.state == NegotiationState.ESCALATED)
            .order_by(NegotiationORM.updated_at.desc(), NegotiationORM.id.desc())
        )
        return [
            NegotiationSessionDTO.from_record(self.negotiations.get_by_id(row.id))
            for row in rows
        ]

    def decide(self, user: UserEntity, session_id: int,
               request: AdminDecisionRequest) -> NegotiationSessionDTO:
        self._require_admin(user)
        with self._write():
            record = self.negotiations.get_by_id(session_id)
            if record is None:
                raise AppError(404, "会话不存在")
            session = record.session
            if session.state != NegotiationState.ESCALATED:
                raise AppError(409, "当前会话不在待复核状态")

            if request.decision == "approve":
                plan = record.handover_plan
                if request.handover_plan:
                    candidate = HandoverPlanEntity(
                        negotiation_id=session_id,
                        meeting_point=request.handover_plan.meeting_point,
                        time_slot=request.handover_plan.time_slot,
                    )
                    if candidate.meeting_point not in CAMPUS_ZONES or not valid_slot(candidate.time_slot):
                        raise AppError(400, "交接地点或时段无效")
                    plan = candidate
                if plan is None or not plan.is_valid():
                    plan = HandoverPlanEntity.admin_default()
                updated = replace(
                    session,
                    state=NegotiationStateMachine.transition(
                        session.state, NegotiationState.APPROVED, plan
                    ),
                    admin_decision=AdminDecision.APPROVE,
                    admin_note=request.note,
                    decision_reason="管理员复核通过",
                )
                self.items.set_status(session.lost_item_id, session.found_item_id, ItemStatus.MATCHED)
                record = replace(record, session=updated, handover_plan=plan, messages=[])
            else:
                updated = replace(
                    session,
                    state=NegotiationStateMachine.transition(session.state, NegotiationState.REJECTED),
                    admin_decision=AdminDecision.REJECT,
                    admin_note=request.note,
                    decision_reason="管理员复核拒绝",
                )
                self.items.set_status(session.lost_item_id, session.found_item_id, ItemStatus.OPEN)
                record = replace(record, session=updated, handover_plan=None, messages=[])

            saved = self.negotiations.save(record)
            self.db.add(AuditLogORM(
                actor_id=user.id,
                negotiation_id=session_id,
                action="ADMIN_RESOLVED",
                detail_json=json.dumps({
                    "decision": request.decision,
                    "note": request.note,
                    "arbiter_decision": session.arbiter_decision.value
                    if session.arbiter_decision else None,
                }, ensure_ascii=False),
            ))
            return NegotiationSessionDTO.from_record(saved)
