"""Public extraction, isolated private verification and BB-07 cache behavior."""

import json
from hashlib import sha256
from secrets import token_hex
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.agents.llm_adapter import OfflineHeuristicAdapter, OpenAICompatibleAdapter, cache_key
from app.core.config import Settings
from app.infrastructure.orm_models import LLMCacheORM
from app.infrastructure.repositories.llm_cache_repo import LLMCacheRepository

TEXT = "昨天下午在图书馆三楼丢了一个黑色索尼降噪耳机，壳上有小猫贴纸"
FEATURES = {
    "category": "electronics",
    "color": "黑色",
    "brand": "索尼",
    "campus_zone": "library",
    "tags": ["耳机", "降噪", "贴纸"],
}


def online_settings(base: Settings | None = None) -> Settings:
    settings = base or Settings(_env_file=None, app_env="development", secret_key=token_hex(32))
    return settings.model_copy(update={
        "llm_enabled": True,
        "llm_base_url": "https://example.invalid/v1/",
        "llm_api_key": token_hex(),
        "llm_model": "mock-model",
        "llm_timeout_seconds": 3,
    })


def upstream(content: str, status: int = 200) -> httpx.Response:
    return httpx.Response(
        status,
        json={"choices": [{"message": {"content": content}}]},
        request=httpx.Request("POST", "https://example.invalid/v1/chat/completions"),
    )


def test_public_extraction_offline() -> None:
    adapter = OfflineHeuristicAdapter()
    assert adapter.extract_structured_features(TEXT) == {**FEATURES, "source": "offline_heuristic"}
    assert adapter.extract_structured_features("一食堂校园卡")["category"] == "card"
    assert adapter.extract_structured_features("教学楼 A 座的钥匙")["campus_zone"] == "teaching_building_a"
    assert adapter.extract_structured_features("位置未知")["campus_zone"] == ""
    assert adapter.extract_structured_features("图书馆门口的眼镜")["category"] == "accessory"


def test_online_is_opt_in_and_answers_stay_local() -> None:
    with patch("httpx.post") as post:
        disabled_settings = online_settings().model_copy(update={"llm_enabled": False})
        disabled = OpenAICompatibleAdapter(disabled_settings)
        assert disabled.extract_structured_features(TEXT)["source"] == "offline_heuristic"
        score = OpenAICompatibleAdapter(online_settings()).judge_semantic_similarity
        assert score("ＡB-123", "ab123") == 1
        assert score("猫咪", "外壳上贴着小猫的照片") >= 0.85
        assert score("红色三角贴纸", "红") < 0.45
        assert score("雪山图片", "雪山风景") > 0
        assert score("蓝色花纹", "完全不知道") == 0
        assert score("", "") == 0
        post.assert_not_called()


def test_adapter_rejects_whole_item_before_http() -> None:
    adapter = OpenAICompatibleAdapter(online_settings())
    with patch("httpx.post") as post, pytest.raises(TypeError):
        adapter.extract_structured_features({"private_features": []})  # type: ignore[arg-type]
    post.assert_not_called()


def test_serialized_private_fields_stay_local() -> None:
    adapter = OpenAICompatibleAdapter(online_settings())
    with patch("httpx.post") as post:
        result = adapter.extract_structured_features('{"expected_answer_canonical": "private"}')
        assert result["source"] == "offline_heuristic"
        post.assert_not_called()


def test_http_request_only_sends_public_description() -> None:
    settings = online_settings()
    with patch("httpx.post", return_value=upstream(json.dumps(FEATURES))) as post:
        result = OpenAICompatibleAdapter(settings).extract_structured_features(TEXT)
        assert result == {**FEATURES, "source": "llm_live"}
        assert post.call_args.args[0] == "https://example.invalid/v1/chat/completions"
        assert post.call_args.kwargs["timeout"] == 3
        body = post.call_args.kwargs["json"]
        assert body["messages"][-1] == {"role": "user", "content": TEXT}
        assert body["model"] == settings.llm_model


def test_upstream_failures_use_local_result() -> None:
    adapter = OpenAICompatibleAdapter(online_settings())
    failures = [
        httpx.ReadTimeout("timeout"),
        upstream("", 503),
        upstream("not JSON"),
        upstream("{}"),
        upstream(json.dumps({**FEATURES, "category": "unknown"})),
        upstream(json.dumps({**FEATURES, "campus_zone": "unknown"})),
        upstream(json.dumps({**FEATURES, "tags": [123]})),
        upstream(json.dumps({**FEATURES, "private_features": []})),
    ]
    with patch("httpx.post", side_effect=failures):
        for _ in failures:
            result = adapter.extract_structured_features(TEXT)
            assert result == {**FEATURES, "source": "offline_heuristic"}


def test_cache_key_includes_model_version_task_and_normalized_text() -> None:
    expected = sha256("v1:extract_features:model:黑色 sony".encode()).hexdigest()
    assert cache_key("model", "  黑色   ＳONY  ") == expected
    assert cache_key("other", "黑色 sony") != expected


def test_repository_counts_hits_without_owning_transaction() -> None:
    engine = create_engine("sqlite://")
    LLMCacheORM.__table__.create(engine)
    with Session(engine, autoflush=False) as db:
        repository = LLMCacheRepository(db)
        key = cache_key("model", TEXT)
        live = {**FEATURES, "source": "llm_live"}
        repository.put(key, "model", {**FEATURES, "source": "offline_heuristic"})
        assert repository.get(key) is None
        repository.put(key, "model", live)
        assert repository.metrics() == (1, 0)
        assert repository.get(key) == live
        repository.put(key, "model", live)
        assert repository.metrics() == (1, 1)
        db.rollback()
        assert repository.metrics() == (0, 0)


def test_bb07_live_hit_and_uncached_fallback(
    client: TestClient, headers: dict[str, str], settings: Settings
) -> None:
    endpoint = "/api/v1/agents/extract-features"

    def extract(text: str) -> dict:
        response = client.post(endpoint, headers=headers, json={"text": text})
        assert response.status_code == 200, response.text
        return response.json()["data"]

    responses = [upstream(json.dumps(FEATURES)), httpx.ReadTimeout("timeout"), upstream("invalid")]
    with (
        patch.object(client.app.state, "settings", online_settings(settings)),
        patch("httpx.post", side_effect=responses) as post,
    ):
        assert extract(TEXT) == {**FEATURES, "source": "llm_live"}
        metrics = client.get("/api/v1/agents/metrics", headers=headers).json()["data"]
        assert (metrics["llm_cache_entries"], metrics["llm_cache_total_hits"]) == (1, 0)
        assert extract(TEXT) == {**FEATURES, "source": "llm_cache"}
        assert post.call_count == 1
        for _ in range(2):
            assert extract("黑色背包")["source"] == "offline_heuristic"
        assert post.call_count == 3
        metrics = client.get("/api/v1/agents/metrics", headers=headers).json()["data"]
        assert (metrics["llm_cache_entries"], metrics["llm_cache_total_hits"]) == (1, 1)
