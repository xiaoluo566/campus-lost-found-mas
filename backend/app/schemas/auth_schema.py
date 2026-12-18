from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, field_validator

from app.domain.enums import UserRole


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_no: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=32, pattern=r"^[a-zA-Z0-9_-]+$")
    ]
    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            to_lower=True,
            max_length=128,
            pattern=r"^[^@\s.]+(?:\.[^@\s.]+)*@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$",
        ),
    ]
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    password: SecretStr = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def reject_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("密码不得全为空白")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    password: SecretStr = Field(min_length=1, max_length=128)


class UserDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_no: str
    email: str
    username: str
    role: UserRole
    reputation_score: int
    created_at: datetime


class LoginResponse(BaseModel):
    access_token: str = Field(repr=False)
    token_type: Literal["bearer"] = "bearer"
    user: UserDTO
