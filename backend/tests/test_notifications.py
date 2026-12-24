from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import create_access_token
from app.infrastructure.orm_models import ItemORM, NotificationORM


def bearer(user_id: int, settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, settings)}"}


def test_notifications_are_private_and_can_be_marked_read(
    client: TestClient, db, users, settings: Settings
):
    db.add_all([
        NotificationORM(user_id=users[0], category="match_found", title="发现匹配",
                        body="请查看匹配物品"),
        NotificationORM(user_id=users[1], category="handover", title="交接完成",
                        body="双方已确认"),
    ])
    db.commit()
    response = client.get("/api/v1/notifications", headers=bearer(users[0], settings))
    assert response.status_code == 200
    assert response.json()["data"]["unread_count"] == 1
    assert len(response.json()["data"]["items"]) == 1
    notification_id = response.json()["data"]["items"][0]["id"]

    denied = client.patch(f"/api/v1/notifications/{notification_id}/read",
                          headers=bearer(users[1], settings))
    assert denied.status_code == 403
    read = client.patch(f"/api/v1/notifications/{notification_id}/read",
                        headers=bearer(users[0], settings))
    assert read.status_code == 200
    assert read.json()["data"]["is_read"] is True
    assert client.get("/api/v1/notifications?unread_only=true",
                      headers=bearer(users[0], settings)).json()["data"]["items"] == []


def test_public_stats_counts_open_items_and_negotiations(client: TestClient, db, users):
    db.add_all([
        ItemORM(owner_id=users[0], item_type="lost", title="lost", category="other",
                campus_zone="library", event_time=datetime(2026, 12, 18, 14, 30, tzinfo=UTC),
                public_summary="lost", tags_json="[]", finder_preferences_json="{}",
                private_features_json="[]", status="open"),
        ItemORM(owner_id=users[1], item_type="found", title="found", category="other",
                campus_zone="library", event_time=datetime(2026, 12, 18, 14, 30, tzinfo=UTC),
                public_summary="found", tags_json="[]", finder_preferences_json="{}",
                private_features_json="[]", status="closed"),
    ])
    db.commit()
    response = client.get("/api/v1/stats/overview")
    assert response.status_code == 200
    stats = response.json()["data"]
    assert stats["total_items"] == 2
    assert stats["open_lost"] == 1
    assert stats["open_found"] == 0
    assert stats["recovery_rate"] == 0
    assert stats["avg_bargain_rounds"] == 0
