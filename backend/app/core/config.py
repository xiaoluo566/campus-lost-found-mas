from pathlib import Path
from secrets import token_urlsafe
from typing import Annotated, Literal

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
_DEVELOPMENT_KEY = token_urlsafe(32)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    app_env: str = "development"
    app_name: str = "campus-lost-found-mas"
    database_url: str = "sqlite:///./data/campus_lost_found.db"
    upload_dir: Path = Path("./data/uploads")
    max_upload_bytes: int = Field(default=5242880, gt=0)
    secret_key: str = Field(default="", repr=False, exclude=True)
    access_token_expire_minutes: int = Field(default=720, gt=0)
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:80", "http://127.0.0.1",
    ]
    llm_enabled: bool = False
    llm_base_url: str = ""
    llm_api_key: str = Field(default="", repr=False, exclude=True)
    llm_model: str = ""
    llm_timeout_seconds: float = Field(default=15, gt=0, allow_inf_nan=False)

    @field_validator("database_url")
    @classmethod
    def resolve_database(cls, url: str) -> str:
        prefix = "sqlite:///"
        if not url.startswith(prefix) or url == "sqlite:///:memory:":
            return url
        name, separator, query = url.removeprefix(prefix).partition("?")
        path = (BACKEND_DIR / name).resolve()
        return f"{prefix}{path.as_posix()}{separator}{query}"

    @field_validator("upload_dir")
    @classmethod
    def resolve_upload_dir(cls, path: Path) -> Path:
        return (BACKEND_DIR / path).resolve()

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_origins(cls, origins: str | list[str]) -> list[str]:
        if isinstance(origins, str):
            return [value.strip() for value in origins.split(",") if value.strip()]
        return origins

    @field_validator("secret_key")
    @classmethod
    def validate_key(cls, key: str, info: ValidationInfo) -> str:
        if key.strip() in {"", "change-me-in-production"}:
            if info.data.get("app_env") != "development":
                raise ValueError("非开发环境必须配置独立的 SECRET_KEY")
            return _DEVELOPMENT_KEY
        return key

    @property
    def llm_mode(self) -> Literal["offline_heuristic", "openai_compatible"]:
        if self.llm_enabled and self.llm_base_url and self.llm_api_key and self.llm_model:
            return "openai_compatible"
        return "offline_heuristic"
