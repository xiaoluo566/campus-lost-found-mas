from pathlib import Path
from secrets import token_urlsafe
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.logging_config import configure_logging
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.infrastructure.orm_models import UserORM

AUTH = "/api/v1/auth"
USER = {
    "student_no": "2023001001",
    "email": "alice@campus.edu.cn",
    "username": "Alice",
    "password": token_urlsafe(18),
}


def test_app_logging_preserves_server_handlers() -> None:
    with patch("logging.basicConfig") as configure:
        configure_logging()
    assert configure.call_count == 1
    assert not configure.call_args.kwargs.get("force")


def test_register_login_and_current_user(client: TestClient, db: Session) -> None:
    response = client.post(f"{AUTH}/register", json=USER)
    assert response.status_code == 201
    user = response.json()["data"]
    assert set(user) == {
        "id", "student_no", "email", "username", "role", "reputation_score", "created_at"
    }
    assert user["role"] == "student" and user["reputation_score"] == 100
    row = db.get(UserORM, user["id"])
    assert row is not None and verify_password(USER["password"], row.password_hash)
    for account in (USER["student_no"], USER["email"].upper()):
        credentials = {"account": account, "password": USER["password"]}
        login = client.post(f"{AUTH}/login", json=credentials)
        assert login.status_code == 200
        data = login.json()["data"]
        assert data["token_type"] == "bearer" and data["user"] == user
        headers = {"Authorization": f"Bearer {data['access_token']}"}
        assert client.get(f"{AUTH}/me", headers=headers).json()["data"] == user


def test_duplicate_email_or_student_no(client: TestClient) -> None:
    assert client.post(f"{AUTH}/register", json=USER).status_code == 201
    for change in (
        {"email": "bob@campus.edu.cn"},
        {"student_no": "2023001002", "email": USER["email"].upper()},
    ):
        result = client.post(f"{AUTH}/register", json={**USER, **change})
        assert result.status_code == 409 and result.json()["code"] == 40901


def test_unauthorized(client: TestClient, settings: Settings) -> None:
    assert client.post(f"{AUTH}/register", json=USER).status_code == 201
    for account in ("unknown", USER["student_no"]):
        credentials = {"account": account, "password": token_urlsafe(16)}
        response = client.post(f"{AUTH}/login", json=credentials)
        assert response.status_code == 401 and response.json()["code"] == 40101
    missing_user = create_access_token(987654, settings)
    for headers in (
        {},
        {"Authorization": "Bearer invalid"},
        {"Authorization": f"Bearer {missing_user}"},
    ):
        response = client.get(f"{AUTH}/me", headers=headers)
        assert response.status_code == 401 and response.json()["code"] == 40101


def test_bad_input_never_echoes_credentials(client: TestClient) -> None:
    changes = ({"role": "admin"}, {"email": "invalid"}, {"username": " "}, {"password": " " * 8})
    for change in changes:
        response = client.post(f"{AUTH}/register", json={**USER, **change})
        assert response.status_code == 422 and response.json()["code"] == 40001
        assert USER["password"] not in response.text


def test_salted_password_hash() -> None:
    digest = hash_password(USER["password"])
    assert digest != hash_password(USER["password"])
    assert USER["password"] not in digest
    assert verify_password(USER["password"], digest)
    assert not verify_password(token_urlsafe(), digest)
    assert not verify_password(USER["password"], "broken")


def test_token_signature_and_expiry() -> None:
    settings = Settings(secret_key=token_urlsafe(32))
    token = create_access_token(12, settings)
    assert decode_access_token(token, settings) == 12
    with pytest.raises(AppError):
        decode_access_token(token.replace("12.", "13.", 1), settings)
    with pytest.raises(AppError):
        decode_access_token(token, Settings(secret_key=token_urlsafe(32)))
    expired = settings.model_copy(update={"access_token_expire_minutes": -1})
    with pytest.raises(AppError):
        decode_access_token(create_access_token(12, expired), settings)


def test_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "change-me-in-production")
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings()
    monkeypatch.setenv("SECRET_KEY", token_urlsafe(32))
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173, http://localhost:80")
    settings = Settings(
        database_url="sqlite:///./data/example.db",
        upload_dir=Path("./data/uploads"),
        llm_enabled=False,
    )
    backend = Path(__file__).resolve().parents[1]
    assert settings.database_url == f"sqlite:///{backend.as_posix()}/data/example.db"
    assert settings.upload_dir == backend / "data" / "uploads"
    assert settings.cors_origins == ["http://localhost:5173", "http://localhost:80"]
    assert settings.llm_mode == "offline_heuristic"


def test_dotenv_precedence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("APP_NAME=dotenv-app\nDATABASE_URL=sqlite:///:memory:\n", encoding="utf-8")
    monkeypatch.delenv("APP_NAME", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("SECRET_KEY", "change-me-in-production")
    settings = Settings(_env_file=env_file)
    assert settings.secret_key and settings.secret_key != "change-me-in-production"
    assert settings.database_url == "sqlite:///:memory:"
    assert settings.app_name == "dotenv-app"
    monkeypatch.setenv("APP_NAME", "env-app")
    assert Settings(_env_file=env_file).app_name == "env-app"
