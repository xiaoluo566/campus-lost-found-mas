from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import create_access_token
from app.infrastructure.orm_models import ItemORM


def bearer(user_id: int, settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, settings)}"}


def payload(**overrides):
    values = {
        "item_type": "found",
        "title": "黑色耳机",
        "category": "electronics",
        "campus_zone": "library",
        "event_time": "2026-12-18T14:30:00+08:00",
        "public_summary": "图书馆三楼拾获耳机",
        "private_features": [{
            "feature_key": "sticker",
            "prompt_hint": "盒子上的贴纸",
            "expected_answer": "白色柴犬",
        }],
    }
    return {**values, **overrides}


def test_item_crud_and_private_feature_redaction(client: TestClient, users, settings: Settings):
    owner = bearer(users[1], settings)
    created = client.post("/api/v1/items", headers=owner, json=payload())
    assert created.status_code == 201
    data = created.json()["data"]
    item_id = data["id"]
    assert data["private_feature_count"] == 1
    assert "private_features" not in data
    assert "白色柴犬" not in created.text

    listing = client.get("/api/v1/items?item_type=found&keyword=耳机")
    assert listing.status_code == 200
    assert listing.json()["data"]["total"] == 1
    assert listing.json()["data"]["items"][0]["id"] == item_id

    denied = client.patch("/api/v1/items/" + str(item_id),
                          headers=bearer(users[0], settings), json={"title": "改名"})
    assert denied.status_code == 403

    updated = client.patch(f"/api/v1/items/{item_id}", headers=owner,
                           json={"title": "新标题", "private_features": []})
    assert updated.status_code == 200
    assert updated.json()["data"]["title"] == "新标题"
    assert updated.json()["data"]["private_feature_count"] == 0

    closed = client.delete(f"/api/v1/items/{item_id}", headers=owner)
    assert closed.status_code == 200
    assert closed.json()["data"] == {"deleted_item_id": item_id, "status": "closed"}


def test_item_upload_validates_content_and_serves_saved_image(
    client: TestClient, users, settings: Settings
):
    owner = bearer(users[0], settings)
    created = client.post("/api/v1/items", headers=owner, json=payload(item_type="lost"))
    item_id = created.json()["data"]["id"]
    invalid = client.post(
        f"/api/v1/items/{item_id}/image", headers=owner,
        files={"file": ("fake.png", b"not png", "image/png")},
    )
    assert invalid.status_code == 400

    png = b"\x89PNG\r\n\x1a\n" + b"payload"
    response = client.post(
        f"/api/v1/items/{item_id}/image", headers=owner,
        files={"file": ("item.png", png, "image/png")},
    )
    assert response.status_code == 200
    image_url = response.json()["data"]["image_url"]
    assert client.get(image_url).content == png


def test_item_update_requires_open_status(client: TestClient, users, settings: Settings):
    owner = bearer(users[0], settings)
    created = client.post("/api/v1/items", headers=owner, json=payload(item_type="lost"))
    item_id = created.json()["data"]["id"]
    with client.app.state.sessions() as db:
        db.get(ItemORM, item_id).status = "matched"
        db.commit()
    response = client.patch(f"/api/v1/items/{item_id}", headers=owner,
                            json={"title": "不应更新"})
    assert response.status_code == 409

