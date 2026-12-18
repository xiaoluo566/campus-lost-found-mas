import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text

from app.infrastructure.orm_models import (
    AgentMessageORM, ItemORM, NegotiationORM, VerificationChallengeORM, UserORM,
)
from tests.conftest import bearer
from app.domain.enums import EventType
from app.infrastructure.orm_models import AuditLogORM, HandoverPlanORM

BASE = "/api/v1/negotiations"
SECRETS = ["松鼠图案873X", "紫罗兰蝴蝶592Y"]


@pytest.fixture
def pair(db, users):
    features = [{"feature_key": key, "prompt_hint": f"请说明{answer}", "expected_answer": answer}
                for key, answer in zip(["sticker", "engraving"], SECRETS)]
    items = [ItemORM(owner_id=owner, item_type=kind, category="electronics", title="黑色降噪耳机",
                     campus_zone="library", public_summary="图书馆黑色耳机", event_time=datetime.now(UTC),
                     private_features_json=json.dumps(features if kind == "found" else []))
             for owner, kind in zip(users, ["lost", "found"])]
    db.add_all(items)
    db.commit()
    return {"lost_item_id": items[0].id, "found_item_id": items[1].id}


def clean(response, expected=200):
    assert response.status_code == expected, response.text
    for token in SECRETS + ["private_features", "expected_answer", "attempt_history", "seeker_answer"]:
        assert token not in response.text
    return response.json()["data"]


def reply(client, headers, session, answers):
    return client.post(f"{BASE}/{session['id']}/respond", headers=headers, json={
        "answers": [{"challenge_id": q["id"], "answer": a}
                    for q, a in zip(session["challenges"], answers)],
        "seeker_preferences": {"preferred_zones": ["library"],
                               "preferred_slots": ["次日 12:30-13:00"], "urgency": 0.7}})


def statuses(db):
    return set(db.scalars(select(ItemORM.status)))


def test_same_owner_is_not_a_claim_candidate(client, db, pair, headers, users):
    db.get(ItemORM, pair["found_item_id"]).owner_id = users[0]
    db.commit()
    result = clean(client.get(f"{BASE}/match/{pair['lost_item_id']}", headers=headers))
    assert result["candidates"] == []
    assert client.post(BASE + "/start", headers=headers, json=pair).status_code == 400
    assert client.get(f"{BASE}/match/{pair['found_item_id']}", headers=headers).status_code == 400


def test_conflicting_claims_release_losing_item(client, db, pair, users, settings, headers):
    second = ItemORM(owner_id=users[2], item_type="lost", category="electronics", title="耳机",
                     campus_zone="library", public_summary="无线耳机", event_time=datetime.now(UTC))
    db.add(second)
    db.commit()
    requests = [(pair, headers), (dict(pair, lost_item_id=second.id), bearer(users[2], settings))]

    def start(args):
        payload, auth = args
        return client.post(BASE + "/start", headers=auth, json=payload).json()["code"]

    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(start, requests))
    assert sorted(codes) == [0, 40901]
    db.expire_all()
    for (payload, _), code in zip(requests, codes):
        expected = "open" if code else "negotiating"
        assert db.get(ItemORM, payload["lost_item_id"]).status == expected


def test_event_failure_rolls_back_entire_decision(client, db, pair, headers):
    start = clean(client.post(BASE + "/start", headers=headers, json=pair), 201)

    def fail(event):
        assert event.negotiation_id == start["id"]
        assert all(secret not in repr(event) for secret in SECRETS)
        raise RuntimeError("subscriber failed")

    client.app.state.bus.subscribe(EventType.ARBITER_APPROVED, fail)
    with pytest.raises(RuntimeError, match="subscriber failed"):
        reply(client, headers, start, SECRETS)
    assert clean(client.get(f"{BASE}/{start['id']}", headers=headers)) == start
    assert db.scalar(select(AuditLogORM)) is None
    assert db.scalar(select(HandoverPlanORM)) is None
    assert statuses(db) == {"negotiating"}


def test_invalid_preferences_do_not_consume_attempts(client, pair, headers):
    start = clean(client.post(BASE + "/start", headers=headers, json=pair), 201)
    path = f"{BASE}/{start['id']}"
    assert client.post(path + "/confirm-handover", headers=headers).status_code == 409
    for prefs in [{"preferred_zones": ["unknown"]}, {"preferred_slots": ["invalid"]}]:
        payload = {"answers": [{"challenge_id": c["id"], "answer": a}
                               for c, a in zip(start["challenges"], SECRETS)],
                   "seeker_preferences": prefs}
        clean(client.post(path + "/respond", headers=headers, json=payload), 422)
    assert clean(client.get(path, headers=headers)) == start


def test_full_flow(client, db, pair, headers, users, settings):
    assert clean(client.get(BASE + "/demo-items"))["found_items"]
    result = clean(client.get(f"{BASE}/match/{pair['lost_item_id']}", headers=headers))
    assert result["candidates"][0]["found_item"]["id"] == pair["found_item_id"]
    assert len(result["candidates"][0]["breakdown"]) == 5
    start = clean(client.post(BASE + "/start", headers=headers, json=pair), 201)
    assert start["state"] == "CHALLENGING" and statuses(db) == {"negotiating"}
    path = f"{BASE}/{start['id']}"
    other, finder = [bearer(uid, settings) for uid in users[1:][::-1]]
    assert client.get(path, headers=other).json()["code"] == 40301
    assert clean(client.get(BASE + "/list", headers=other)) == []
    assert reply(client, finder, start, SECRETS).json()["code"] == 40301
    bad = {"answers": [{"challenge_id": 9999, "answer": SECRETS[0]}]}
    assert client.post(path + "/respond", headers=headers, json=bad).json()["code"] == 40001
    approved = clean(reply(client, headers, start, SECRETS))
    assert approved["arbiter_decision"] == "AUTO_APPROVE" and approved["handover_plan"]
    assert statuses(db) == {"matched"}
    assert reply(client, headers, start, SECRETS).json()["code"] == 40901
    assert clean(client.get(path, headers=finder)) == approved
    assert clean(client.get(BASE + "/list", headers=headers)) == [approved]
    confirm = path + "/confirm-handover"
    assert client.post(confirm, headers=other).status_code == 403
    for actor, state in [(headers, "APPROVED"), (headers, "APPROVED"),
                         (finder, "COMPLETED"), (finder, "COMPLETED")]:
        assert clean(client.post(confirm, headers=actor))["state"] == state
    assert statuses(db) == {"closed"}
    for row in db.scalars(select(AgentMessageORM)):
        assert all(secret not in row.summary + str(json.loads(row.content_json)) for secret in SECRETS)


def test_evidence_history(client, db, pair, headers):
    session = clean(client.post(BASE + "/start", headers=headers, json=pair), 201)
    for count in range(1, 4):
        session = clean(reply(client, headers, session, [SECRETS[0], "错误"]))
        assert session["evidence_attempt_count"] == count
        assert session["state"] == ("NEED_EVIDENCE" if count < 3 else "REJECTED")
        if count < 3:
            assert session["agent_messages"][-1]["content"]["remaining_attempts"] == 3 - count
    assert reply(client, headers, session, SECRETS).status_code == 409
    assert statuses(db) == {"open"}
    for row in db.scalars(select(VerificationChallengeORM)):
        assert [a["attempt"] for a in json.loads(row.attempt_history_json)] == [1, 2, 3]


def test_high_value(client, db, pair, headers):
    db.get(ItemORM, pair["lost_item_id"]).estimated_value = 3500
    db.commit()
    session = clean(client.post(BASE + "/start", headers=headers, json=pair), 201)
    result = clean(reply(client, headers, session, SECRETS))
    assert result["state"] == "ESCALATED" and result["handover_plan"]
    assert statuses(db) == {"negotiating"}


def test_atomic_start_and_timeout(client, db, pair, headers):
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda _: client.post(BASE + "/start", json=pair, headers=headers), range(2)))
    assert sorted(r.json()["code"] for r in responses) == [0, 40901]
    session = db.scalars(select(NegotiationORM)).one()
    session.updated_at = datetime.now(UTC) - timedelta(hours=49)
    db.commit()
    assert clean(client.get(f"{BASE}/{session.id}", headers=headers))["state"] == "REJECTED"
    assert statuses(db) == {"open"}


def test_access_and_storage(client, db, pair, users, settings, headers):
    for pragma, expected in [("journal_mode", "wal"), ("foreign_keys", 1), ("busy_timeout", 5000)]:
        assert db.scalar(text(f"PRAGMA {pragma}")) == expected
    other = bearer(users[2], settings)
    assert client.post(BASE + "/start", headers=other, json=pair).status_code == 403
    assert client.get(BASE + "/999", headers=headers).status_code == 404
    assert client.post(BASE + "/start", headers=headers, json=dict(pair, found_item_id=999)).status_code == 404
    db.get(UserORM, users[2]).role = "admin"
    db.commit()
    start = clean(client.post(BASE + "/start", headers=other, json=pair), 201)
    assert start["seeker_id"] == users[0]
    assert clean(client.get(BASE + "/list", headers=other))
    assert reply(client, other, start, SECRETS).status_code == 403
    assert clean(reply(client, headers, start, ["？", "错误"]))["state"] == "REJECTED"
    assert statuses(db) == {"open"}
    assert clean(client.get("/api/v1/agents/metrics", headers=headers))["decision_counts"]["REJECT_SUSPICIOUS"] == 1
    assert len(clean(client.get("/api/v1/agents/registry"))["campus_zones"]) == 10
