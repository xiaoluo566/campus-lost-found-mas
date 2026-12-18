from fastapi import APIRouter

from app.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["admin"])

# TODO(Member B) 接入正式请求校验、权限控制和响应模型。


@router.get("/escalations", status_code=501)
def list_escalations() -> None:
    AdminService.unavailable()


@router.post("/escalations/{session_id}/decide", status_code=501)
def decide_escalation(session_id: str) -> None:
    AdminService.unavailable()
