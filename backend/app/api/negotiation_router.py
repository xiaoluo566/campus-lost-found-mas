from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.schemas.agent_schema import (
    DemoItemsDTO, MatchResultDTO, NegotiationSessionDTO, RespondRequest, StartRequest,
)
from app.schemas.common import ApiResponse
from .deps import CurrentUser, Negotiations

router = APIRouter(prefix="/negotiations", tags=["认领协商"])
Key = Annotated[int, Path(gt=0, le=2**63-1)]


@router.get("/demo-items")
def demo(service: Negotiations) -> ApiResponse[DemoItemsDTO]:
    return ApiResponse(data=DemoItemsDTO.model_validate(service.demo_items()))


@router.get("/match/{lost_item_id}")
def match(lost_item_id: Key, user: CurrentUser, service: Negotiations,
          top_k: Annotated[int, Query(ge=1, le=100)] = 5) -> ApiResponse[MatchResultDTO]:
    result = service.match_lost_item(user, lost_item_id, top_k)
    return ApiResponse(data=MatchResultDTO.model_validate(result))


@router.post("/start", status_code=201)
def start(request: StartRequest, user: CurrentUser, service: Negotiations) -> ApiResponse[NegotiationSessionDTO]:
    record = service.start_session(user, request.lost_item_id, request.found_item_id)
    return ApiResponse(data=NegotiationSessionDTO.from_record(record))


@router.get("/list")
def sessions(user: CurrentUser, service: Negotiations) -> ApiResponse[list[NegotiationSessionDTO]]:
    return ApiResponse(data=[NegotiationSessionDTO.from_record(r) for r in service.list_sessions(user)])


@router.get("/{session_id}")
def detail(session_id: Key, user: CurrentUser, service: Negotiations) -> ApiResponse[NegotiationSessionDTO]:
    return ApiResponse(data=NegotiationSessionDTO.from_record(service.detail(user, session_id)))


@router.post("/{session_id}/respond")
def respond(session_id: Key, request: RespondRequest, user: CurrentUser,
            service: Negotiations) -> ApiResponse[NegotiationSessionDTO]:
    record = service.submit_response(user, session_id, request)
    return ApiResponse(data=NegotiationSessionDTO.from_record(record))


@router.post("/{session_id}/confirm-handover")
def confirm(session_id: Key, user: CurrentUser, service: Negotiations) -> ApiResponse[NegotiationSessionDTO]:
    record = service.confirm_handover(user, session_id)
    return ApiResponse(data=NegotiationSessionDTO.from_record(record))
