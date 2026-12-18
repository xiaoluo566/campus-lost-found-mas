"""SQLite engine configuration. Transaction boundaries belong to services."""

import sqlite3
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.pool import ConnectionPoolEntry, StaticPool

from app.core.config import BACKEND_DIR
from app.infrastructure.orm_models import Base


def _configure_sqlite(connection: sqlite3.Connection, _: ConnectionPoolEntry) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
    finally:
        cursor.close()


def build_engine(url: str) -> Engine:
    target = make_url(url)
    if target.get_backend_name() != "sqlite":
        raise ValueError("Only SQLite is supported")
    memory = target.database in (None, "", ":memory:")
    if target.database and not memory:
        path = (BACKEND_DIR / Path(target.database)).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        target = target.set(database=path.as_posix())

    engine = create_engine(
        target,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool if memory else None,
        hide_parameters=True,
    )
    event.listen(engine, "connect", _configure_sqlite)
    return engine


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(engine)
