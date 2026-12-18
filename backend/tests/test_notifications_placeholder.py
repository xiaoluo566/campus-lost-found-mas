import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.schemas.admin_schema import AdminDecisionRequest
from app.schemas.notification_schema import NotificationListDTO
from app.schemas.stats_schema import StatsOverviewDTO


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/notifications?unread_only=true"),
        ("PATCH", "/notifications/1/read"),
        ("GET", "/admin/escalations"),
        ("POST", "/admin/escalations/1/decide"),
        ("GET", "/stats/overview"),
    ],
)
def test_notifications_admin_stats_placeholder(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, f"/api/v1{path}")
    assert response.status_code == 501
    body = response.json()
    assert body["code"] == 50100 and body["message"] and body["data"] is None


def test_admin_decision_contract() -> None:
    assert AdminDecisionRequest(decision="approve").handover_plan is None
    with pytest.raises(ValidationError):
        AdminDecisionRequest.model_validate({"decision": "AUTO_APPROVE"})


def test_notification_and_stats_contracts() -> None:
    result = NotificationListDTO.model_validate({
        "items": [{
            "id": 2, "user_id": 4, "negotiation_id": None, "category": "match_found",
            "title": "Match", "body": "Check matches", "is_read": False,
            "created_at": "2026-12-18T15:00:00Z",
        }],
        "unread_count": 1,
    })
    assert result.items[0].negotiation_id is None
    assert set(StatsOverviewDTO.model_fields) == {
        "total_items", "open_lost", "open_found", "total_negotiations",
        "approved_or_completed", "recovery_rate", "avg_bargain_rounds",
    }
