"""SQLite cache of successfully extracted public features."""

import json

from sqlalchemy import func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.domain.interfaces import ILLMCacheRepository
from app.infrastructure.orm_models import LLMCacheORM


class LLMCacheRepository(ILLMCacheRepository):
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, key: str) -> dict | None:
        # Avoid taking SQLite's writer lock during an HTTP request on a miss.
        condition = LLMCacheORM.cache_key == key
        payload = self.db.scalar(select(LLMCacheORM.response_json).where(condition))
        if payload is None:
            return None
        result = json.loads(payload)
        self.db.execute(
            update(LLMCacheORM).where(condition).values(hit_count=LLMCacheORM.hit_count + 1)
        )
        return result

    def put(self, key: str, model: str, result: dict) -> None:
        if result.get("source") != "llm_live":
            return
        statement = insert(LLMCacheORM).values(
            cache_key=key,
            task_type="extract_features",
            model_name=model,
            response_json=json.dumps(result, ensure_ascii=False),
        )
        self.db.execute(statement.on_conflict_do_nothing(index_elements=["cache_key"]))

    def metrics(self) -> tuple[int, int]:
        query = select(
            func.count(LLMCacheORM.cache_key), func.coalesce(func.sum(LLMCacheORM.hit_count), 0)
        )
        entries, hits = self.db.execute(query).one()
        return entries, hits
