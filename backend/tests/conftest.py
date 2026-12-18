from collections.abc import Iterator
from pathlib import Path
from secrets import token_hex

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_access_token
from app.infrastructure.orm_models import UserORM
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, app_env="development", secret_key=token_hex(32),
                    database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
                    upload_dir=tmp_path / "uploads", llm_enabled=False)


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as connection:
        yield connection


@pytest.fixture
def db(client: TestClient) -> Iterator[Session]:
    with client.app.state.sessions() as session:
        yield session


@pytest.fixture
def users(db: Session) -> tuple[int, int, int]:
    rows = [UserORM(student_no=f"2026100{i}", username=name, email=f"user{i}@example.org",
                    password_hash="disabled") for i, name in enumerate(("失主", "拾得者", "路人"))]
    db.add_all(rows)
    db.commit()
    return rows[0].id, rows[1].id, rows[2].id


def bearer(user_id: int, settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, settings)}"}


@pytest.fixture
def headers(users, settings) -> dict[str, str]:
    return bearer(users[0], settings)
