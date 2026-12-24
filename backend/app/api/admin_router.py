from typing import Annotated

from fastapi import APIRouter, Path

from app.schemas.admin_schema import AdminDecisionRequest
from app.schemas.agent_schema import NegotiationSessionDTO
from app.schemas.common import ApiResponse
from app.services.admin_service import AdminService
from .deps import CurrentUser, Database

router = APIRouter(prefix="/admin", tags=["admin"])
Key = Annotated[int, Path(gt=0, le=2**63 - 1)]


@router.get("/escalations")
def list_escalations(user: CurrentUser, db: Database) -> ApiResponse[list[NegotiationSessionDTO]]:
    return ApiResponse(data=AdminService(db).list_escalations(user))


@router.post("/escalations/{session_id}/decide")
def decide_escalation(session_id: Key, request: AdminDecisionRequest,
                      user: CurrentUser, db: Database) -> ApiResponse[NegotiationSessionDTO]:
    return ApiResponse(data=AdminService(db).decide(user, session_id, request))
