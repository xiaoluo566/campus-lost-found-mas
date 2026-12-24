from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import create_access_token
from app.infrastructure.orm_models import AuditLogORM, ItemORM, NegotiationORM, UserORM


def bearer(user_id: int, settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, settings)}"}


def escalated_pair(db, users):
    items = [
        ItemORM(owner_id=users[0], item_type="lost", title="lost", category="other",
                campus_zone="library", event_time=datetime.now(UTC), public_summary="lost",
                status="negotiating"),
        ItemORM(owner_id=users[1], item_type="found", title="found", category="other",
                campus_zone="library", event_time=datetime.now(UTC), public_summary="found",
                status="negotiating"),
    ]
    db.add_all(items)
    db.flush()
    session = NegotiationORM(
        lost_item_id=items[0].id,
        found_item_id=items[1].id,
        seeker_id=users[0],
        finder_id=users[1],
        state="ESCALATED",
        arbiter_decision="ESCALATE_ADMIN",
        decision_reason="风险较高",
        match_breakdown_json=(
            '{"category_score":0,"text_score":0,"spatial_score":0,'
            '"temporal_score":0,"attribute_score":0}'
        ),
    )
    db.add(session)
    db.commit()
    return session.id


def admin_headers(db, users, settings):
    db.get(UserORM, users[2]).role = "admin"
    db.commit()
    return bearer(users[2], settings)


def test_admin_approval_sets_plan_and_audit(client: TestClient, db, users, settings: Settings):
    session_id = escalated_pair(db, users)
    admin = admin_headers(db, users, settings)
    listed = client.get("/api/v1/admin/escalations", headers=admin)
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()["data"]] == [session_id]

    response = client.post(
        f"/api/v1/admin/escalations/{session_id}/decide",
        headers=admin,
        json={"decision": "approve", "note": "核验通过"},
    )
    assert response.status_code == 200, response.text
    result = response.json()["data"]
    assert result["state"] == "APPROVED"
    assert result["handover_plan"]["meeting_point"] == "security_office"
    assert all(item.status == "matched" for item in db.query(ItemORM).all())
    audit = db.query(AuditLogORM).one()
    assert audit.action == "ADMIN_RESOLVED"
    assert "ESCALATE_ADMIN" in audit.detail_json


def test_admin_rejection_releases_items_and_checks_role(
    client: TestClient, db, users, settings: Settings
):
    session_id = escalated_pair(db, users)
    denied = client.post(
        f"/api/v1/admin/escalations/{session_id}/decide",
        headers=bearer(users[0], settings),
        json={"decision": "reject"},
    )
    assert denied.status_code == 403
    admin = admin_headers(db, users, settings)
    response = client.post(
        f"/api/v1/admin/escalations/{session_id}/decide",
        headers=admin,
        json={"decision": "reject", "note": "信息不匹配"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["state"] == "REJECTED"
    assert all(item.status == "open" for item in db.query(ItemORM).all())
