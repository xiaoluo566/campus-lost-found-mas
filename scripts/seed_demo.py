"""Create local development fixtures and run one real handover."""

import json
import os
import sys
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.agents.coordinator import MultiAgentNegotiationOrchestrator
from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.domain.entities import UserEntity, utcnow
from app.domain.enums import NegotiationState, UserRole
from app.infrastructure.database import build_engine, init_db
from app.infrastructure.event_bus import DomainEventBus
from app.infrastructure.orm_models import ItemORM, NegotiationORM
from app.infrastructure.repositories.item_read_repo import ItemReadRepository
from app.infrastructure.repositories.negotiation_repo import NegotiationRepository
from app.infrastructure.repositories.user_repo import UserRepository
from app.schemas.agent_schema import Answer, RespondRequest, SeekerPreferences
from app.schemas.item_schema import PrivateFeatureInput
from app.services.negotiation_service import NegotiationService


def account(repo: UserRepository, name: str, number: str, role: UserRole) -> UserEntity:
    email = f"{name.lower()}@campus.edu.cn"
    # Public fixture credentials are only usable in development.
    password = (os.getenv("DEMO_ADMIN_PASSWORD", "Admin123!") if role == UserRole.ADMIN
                else os.getenv("DEMO_STUDENT_PASSWORD", "Pass1234!"))
    if not 8 <= len(password.strip()) <= 128 or password != password.strip():
        raise SystemExit("Invalid demo password configuration.")
    user = repo.get_by_account(email) or repo.get_by_account(number)
    if user is None:
        return repo.create(UserEntity(
            student_no=number, email=email, username=name, role=role,
            password_hash=hash_password(password),
        ))
    if (user.email != email or user.student_no != number or user.role != role
            or not verify_password(password, user.password_hash)):
        raise SystemExit("Demo account conflict. Existing credentials and roles preserved.")
    return user


@dataclass(frozen=True)
class Example:
    title: str
    category: str
    zone: str
    location: str
    color: str
    brand: str
    value: int
    tags: tuple[str, ...]
    features: tuple[PrivateFeatureInput, ...]


def feature(key: str, hint: str, answer: str) -> PrivateFeatureInput:
    return PrivateFeatureInput(feature_key=key, prompt_hint=hint, expected_answer=answer)


KEYS = Example(
    "银色宿舍钥匙串", "keys", "gym", "体育馆南门长椅旁", "银色", "", 30,
    ("钥匙", "钥匙圈"), (
        feature("accessory", "钥匙圈挂件", "蓝色鲸鱼挂件"),
        feature("mark", "钥匙柄标记", "红色三角形标记"),
    ),
)
OPEN_EXAMPLES = (
    Example("黑色索尼降噪耳机", "electronics", "library", "图书馆三楼自习区",
            "黑色", "索尼", 320, ("耳机", "降噪", "充电盒"), (
                feature("sticker", "充电盒贴纸", "白色柴犬贴纸"),
                feature("damage", "外壳磨损", "右侧两道划痕"),
            )),
    Example("蓝色卡套校园卡", "card", "canteen_1", "第一食堂餐盘回收处",
            "蓝色", "", 20, ("校园卡", "卡套"), (
                feature("contents", "卡套内夹物", "星空书签"),
                feature("accessory", "挂绳样式", "黄色格纹挂绳"),
            )),
    Example("灰色华为平板电脑", "electronics", "lab_center", "实验中心一楼大厅",
            "灰色", "华为", 3500, ("平板", "电脑", "保护套"), (
                feature("lockscreen", "锁屏背景", "雪山日出照片"),
                feature("engraving", "手写笔刻字", "向阳而生"),
            )),
)
SLOT = "工作日 12:30-13:00"


def item(db: Session, owner: UserEntity, example: Example, kind: str) -> int:
    title = ("寻物：" if kind == "lost" else "招领：") + example.title
    existing = db.scalar(select(ItemORM).filter_by(owner_id=owner.id, title=title))
    if existing:
        if existing.item_type != kind or existing.category != example.category:
            raise SystemExit("Demo item conflict. Existing item preserved.")
        return existing.id
    found = kind == "found"
    action = "拾获" if found else "遗失"
    prefs = {"preferred_zones": [example.zone, "security_office"], "preferred_slots": [SLOT]}
    row = ItemORM(
        owner_id=owner.id, item_type=kind, title=title, category=example.category,
        color=example.color, brand=example.brand, estimated_value=example.value,
        campus_zone=example.zone, event_time=utcnow() - timedelta(hours=1 if found else 2),
        public_summary=f"在{example.location}{action}{example.title}。",
        tags_json=json.dumps(example.tags, ensure_ascii=False),
        private_features_json=json.dumps([f.model_dump() for f in example.features] if found else [],
                                         ensure_ascii=False),
        finder_preferences_json=json.dumps(prefs if found else {}, ensure_ascii=False),
    )
    db.add(row)
    db.flush()
    return row.id


def handover(db: Session, alice: UserEntity, bob: UserEntity, lost: int, found: int) -> None:
    service = NegotiationService(db, ItemReadRepository(db), NegotiationRepository(db),
                                 DomainEventBus(), MultiAgentNegotiationOrchestrator())
    previous = db.scalar(select(NegotiationORM).filter_by(
        lost_item_id=lost, found_item_id=found, seeker_id=alice.id, finder_id=bob.id,
    ).order_by(NegotiationORM.id.desc()))
    if previous:
        result = service.detail(alice, previous.id)
    else:
        matches = service.match_lost_item(alice, lost, top_k=5)
        if not any(m["found_item"]["id"] == found for m in matches["candidates"]):
            raise SystemExit("Demo match unavailable. Check existing item status.")
        started = service.start_session(alice, lost, found)
        answers = {f.feature_key: f.expected_answer for f in KEYS.features}
        response = RespondRequest(
            answers=[Answer(challenge_id=c.id, answer=answers[c.feature_key])
                     for c in started.challenges],
            seeker_preferences=SeekerPreferences(preferred_zones=[KEYS.zone, "security_office"],
                                                 preferred_slots=[SLOT]),
        )
        session_id = started.session.id
        service.submit_response(alice, session_id, response)
        service.confirm_handover(alice, session_id)
        result = service.confirm_handover(bob, session_id)
    session = result.session
    if session.state != NegotiationState.COMPLETED:
        raise SystemExit("Incomplete demo session preserved. Review it before retrying.")
    print(f"Demo session #{session.id} {session.state} | {session.arbiter_decision} | "
          f"rounds={session.round_count} messages={len(result.messages)}")


def main() -> None:
    settings = Settings()
    if settings.app_env != "development":
        raise SystemExit("Demo fixtures require APP_ENV=development.")
    engine = build_engine(settings.database_url)
    try:
        init_db(engine)
        with Session(engine) as db:
            db.execute(text("BEGIN IMMEDIATE"))
            repo = UserRepository(db)
            account(repo, "Admin", "DEMO-000", UserRole.ADMIN)
            alice = account(repo, "Alice", "DEMO-001", UserRole.STUDENT)
            bob = account(repo, "Bob", "DEMO-002", UserRole.STUDENT)
            for example in OPEN_EXAMPLES:
                item(db, alice, example, "lost")
                item(db, bob, example, "found")
            lost = item(db, alice, KEYS, "lost")
            found = item(db, bob, KEYS, "found")
            db.commit()
            handover(db, alice, bob, lost, found)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
