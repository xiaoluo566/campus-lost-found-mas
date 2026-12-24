from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.agents.coordinator import MultiAgentNegotiationOrchestrator
from app.agents.llm_adapter import OfflineHeuristicAdapter, OpenAICompatibleAdapter
from app.core.config import Settings
from app.core.exceptions import AppError
from app.domain.entities import UserEntity
from app.infrastructure.repositories.item_read_repo import ItemReadRepository
from app.infrastructure.repositories.llm_cache_repo import LLMCacheRepository
from app.infrastructure.repositories.negotiation_repo import NegotiationRepository
from app.infrastructure.repositories.user_repo import UserRepository
from app.services.auth_service import AuthService
from app.services.negotiation_service import AgentService, NegotiationService
from app.services.item_service import ItemService


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as db:
        yield db


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


Database = Annotated[Session, Depends(get_db)]
Config = Annotated[Settings, Depends(get_settings)]


def get_auth_service(db: Database, settings: Config) -> AuthService:
    return AuthService(UserRepository(db), db, settings)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserEntity:
    if not credentials:
        raise AppError(401, "请先登录")
    return service.authenticate(credentials.credentials)


def get_agent_service(db: Database, settings: Config) -> AgentService:
    online = settings.llm_mode == "openai_compatible"
    client = OpenAICompatibleAdapter(settings) if online else OfflineHeuristicAdapter()
    return AgentService(db, NegotiationRepository(db), LLMCacheRepository(db), client,
                        settings.llm_model if online else None)


def get_negotiation_service(request: Request, db: Database) -> NegotiationService:
    return NegotiationService(db, ItemReadRepository(db), NegotiationRepository(db),
                              request.app.state.bus, MultiAgentNegotiationOrchestrator())


def get_item_service(db: Database, settings: Config) -> ItemService:
    return ItemService(db, settings.upload_dir, settings.max_upload_bytes)


CurrentUser = Annotated[UserEntity, Depends(get_current_user)]
Agents = Annotated[AgentService, Depends(get_agent_service)]
Negotiations = Annotated[NegotiationService, Depends(get_negotiation_service)]
Items = Annotated[ItemService, Depends(get_item_service)]
