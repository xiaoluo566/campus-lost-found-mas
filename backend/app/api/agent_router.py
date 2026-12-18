from fastapi import APIRouter

from app.agents.scoring import CAMPUS_ZONES
from app.domain.enums import AgentRole
from app.schemas.agent_schema import ExtractRequest, FeaturesDTO
from app.schemas.common import ApiResponse
from .deps import Agents, Config, CurrentUser

router = APIRouter(prefix="/agents", tags=["智能体"])


@router.get("/registry")
def registry(settings: Config) -> ApiResponse[dict]:
    roles = {AgentRole.MATCHER: "五维匹配", AgentRole.FINDER: "隐私核验与交接还价",
             AgentRole.SEEKER: "交接提议与让步", AgentRole.ARBITER: "风险仲裁"}
    return ApiResponse(data={
        "agents": [{"agent_id": role.value, "role": role.name, "capability": capability}
                   for role, capability in roles.items()],
        "campus_zones": list(CAMPUS_ZONES.values()), "llm_mode": settings.llm_mode,
    })


@router.get("/metrics")
def metrics(user: CurrentUser, service: Agents) -> ApiResponse[dict]:
    return ApiResponse(data=service.metrics())


@router.post("/extract-features")
def extract(request: ExtractRequest, user: CurrentUser, service: Agents) -> ApiResponse[FeaturesDTO]:
    return ApiResponse(data=FeaturesDTO.model_validate(service.extract(request.text)))
