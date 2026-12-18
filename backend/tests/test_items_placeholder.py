import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.schemas.item_schema import ItemCreateRequest, ItemPublicDTO, ItemUpdateRequest


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/items"),
        ("POST", "/items"),
        ("GET", "/items/1"),
        ("PATCH", "/items/1"),
        ("DELETE", "/items/1"),
        ("POST", "/items/1/image"),
    ],
)
def test_items_placeholder(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, f"/api/v1{path}")
    assert response.status_code == 501
    body = response.json()
    assert body["code"] == 50100 and body["message"] and body["data"] is None


def test_item_public_allowlist() -> None:
    item = ItemCreateRequest(
        item_type="found",
        title="Headphones",
        category="electronics",
        campus_zone="library",
        event_time="2026-12-18T14:30:00+08:00",
        public_summary="Found on floor 3",
    )
    assert item.tags == [] and item.private_features == [] and item.estimated_value == 0
    public = ItemPublicDTO.model_validate({
        **item.model_dump(),
        "id": 1,
        "owner_id": 2,
        "image_url": None,
        "status": "open",
        "private_feature_count": 1,
        "private_features": [{"expected_answer": "hidden"}],
        "private_features_json": "hidden",
        "created_at": item.event_time,
        "updated_at": item.event_time,
    })
    assert "private_features" not in public.model_dump_json()
    assert "hidden" not in public.model_dump_json()


@pytest.mark.parametrize("status", ["negotiating", "matched"])
def test_item_update_blocks_managed_states(status: str) -> None:
    with pytest.raises(ValidationError):
        ItemUpdateRequest.model_validate({"status": status})


def test_item_update_distinguishes_missing_and_null() -> None:
    assert ItemUpdateRequest(status="closed").model_dump(exclude_unset=True) == {
        "status": "closed"
    }
    with pytest.raises(ValidationError):
        ItemUpdateRequest(title=None)
