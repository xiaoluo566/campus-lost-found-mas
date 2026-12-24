import json
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.infrastructure.orm_models import ItemORM, NegotiationORM


class ItemWriteRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, owner_id: int, values: dict) -> ItemORM:
        private_features = values.pop("private_features", [])
        item = ItemORM(
            owner_id=owner_id,
            item_type=values["item_type"].value,
            title=values["title"],
            category=values["category"].value,
            color=values["color"],
            brand=values["brand"],
            campus_zone=values["campus_zone"],
            event_time=values["event_time"],
            estimated_value=values["estimated_value"],
            public_summary=values["public_summary"],
            tags_json=json.dumps(values["tags"], ensure_ascii=False),
            finder_preferences_json=json.dumps(
                values["finder_preferences"], ensure_ascii=False
            ),
            private_features_json=json.dumps(
                [feature.model_dump() if hasattr(feature, "model_dump") else feature
                 for feature in private_features],
                ensure_ascii=False,
            ),
        )
        self.db.add(item)
        self.db.flush()
        return item

    def update_open(self, item_id: int, values: dict) -> ItemORM:
        if values:
            encoded = {}
            for key, value in values.items():
                if key == "category":
                    value = value.value
                elif key == "tags":
                    key, value = "tags_json", json.dumps(value, ensure_ascii=False)
                elif key == "finder_preferences":
                    key = "finder_preferences_json"
                    value = json.dumps(value, ensure_ascii=False)
                elif key == "private_features":
                    key = "private_features_json"
                    value = json.dumps(
                        [feature.model_dump() if hasattr(feature, "model_dump") else feature
                         for feature in value],
                        ensure_ascii=False,
                    )
                encoded[key] = value
            result = self.db.execute(
                update(ItemORM)
                .where(ItemORM.id == item_id, ItemORM.status == "open")
                .values(**encoded, updated_at=datetime.now(UTC))
            )
            if result.rowcount != 1:
                raise AppError(409, "物品状态已变更，请刷新后重试")
        item = self.db.get(ItemORM, item_id)
        if item is None:
            raise AppError(404, "物品不存在")
        return item

    def close_open(self, item_id: int) -> None:
        active = select(NegotiationORM.id).where(
            (NegotiationORM.lost_item_id == item_id)
            | (NegotiationORM.found_item_id == item_id),
            NegotiationORM.state.not_in(("REJECTED", "COMPLETED")),
        )
        if self.db.scalar(active) is not None:
            raise AppError(409, "物品关联了未结束的协商")
        result = self.db.execute(
            update(ItemORM)
            .where(ItemORM.id == item_id, ItemORM.status == "open")
            .values(status="closed", updated_at=datetime.now(UTC))
        )
        if result.rowcount != 1:
            raise AppError(409, "物品状态已变更，请刷新后重试")

    def set_image(self, item_id: int, image_url: str) -> str | None:
        item = self.db.get(ItemORM, item_id)
        if item is None:
            raise AppError(404, "物品不存在")
        if item.status != "open":
            raise AppError(409, "仅开放状态物品可更换图片")
        previous = item.image_url
        item.image_url = image_url
        item.updated_at = datetime.now(UTC)
        self.db.flush()
        return previous

