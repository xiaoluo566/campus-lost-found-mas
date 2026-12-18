import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import sessionmaker
from starlette.exceptions import HTTPException

from app.api import (
    admin_router, agent_router, auth_router, health_router, item_router, negotiation_router,
    notification_router, stats_router,
)
from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.logging_config import configure_logging
from app.infrastructure.database import build_engine, init_db
from app.infrastructure.event_bus import DomainEventBus
from app.schemas.common import ApiResponse

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    config = app.state.settings
    engine = build_engine(config.database_url)
    try:
        init_db(engine)
        config.upload_dir.mkdir(parents=True, exist_ok=True)
        app.state.sessions = sessionmaker(bind=engine)
        yield
    finally:
        engine.dispose()


def error(status: int, message: str) -> JSONResponse:
    code = {422: 40001, 501: 50100, 500: 50000}.get(status, status * 100 + 1)
    envelope = ApiResponse(code=code, message=message, data=None)
    return JSONResponse(envelope.model_dump(), status_code=status)


async def application_error(request: Request, exc: AppError) -> JSONResponse:
    return error(exc.status_code, exc.message)


async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error(422, "请求参数格式或取值不正确")


async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    return error(exc.status_code, "资源不存在" if exc.status_code == 404 else "请求未被接受")


async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Request failed (%s) on %s", type(exc).__name__, request.scope.get("route"))
    return error(500, "服务暂时不可用")


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings()
    api = FastAPI(title=config.app_name, version="1.0.0", lifespan=lifespan)
    api.state.settings = config
    api.state.bus = DomainEventBus()
    api.add_middleware(CORSMiddleware, allow_origins=config.cors_origins,
                       allow_methods=["GET", "POST", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type"])
    api.add_exception_handler(AppError, application_error)
    api.add_exception_handler(RequestValidationError, validation_error)
    api.add_exception_handler(HTTPException, http_error)
    api.add_exception_handler(Exception, unexpected_error)
    for module in (health_router, auth_router, agent_router, negotiation_router,
                   item_router, notification_router, admin_router, stats_router):
        api.include_router(module.router, prefix="/api/v1")
    return api


app = create_app()
