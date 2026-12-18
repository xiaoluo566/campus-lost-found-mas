from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_auth_service, get_current_user
from app.domain.entities import UserEntity
from app.schemas.auth_schema import LoginRequest, LoginResponse, RegisterRequest, UserDTO
from app.schemas.common import ApiResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["认证"])
AuthDependency = Annotated[AuthService, Depends(get_auth_service)]


@router.post("/register", status_code=201)
def register(request: RegisterRequest, service: AuthDependency) -> ApiResponse[UserDTO]:
    return ApiResponse(data=UserDTO.model_validate(service.register(request)))


@router.post("/login")
def login(request: LoginRequest, service: AuthDependency) -> ApiResponse[LoginResponse]:
    return ApiResponse(data=service.login(request))


@router.get("/me")
def me(user: Annotated[UserEntity, Depends(get_current_user)]) -> ApiResponse[UserDTO]:
    return ApiResponse(data=UserDTO.model_validate(user))
