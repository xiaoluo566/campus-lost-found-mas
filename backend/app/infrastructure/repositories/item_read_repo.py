import json

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.domain.entities import ItemEntity
from app.domain.enums import ItemCategory, ItemStatus, ItemType
from app.domain.interfaces import IItemRepository
from app.infrastructure.orm_models import ItemORM


def _entity(row: ItemORM) -> ItemEntity:
    return ItemEntity(
        id=row.id,
        owner_id=row.owner_id,
        item_type=ItemType(row.item_type),
        title=row.title,
        category=ItemCategory(row.category),
        color=row.color,
        brand=row.brand,
        campus_zone=row.campus_zone,
        event_time=row.event_time,
        estimated_value=row.estimated_value,
        public_summary=row.public_summary,
        tags=json.loads(row.tags_json),
        image_url=row.image_url,
        finder_preferences=json.loads(row.finder_preferences_json),
        _private_features=json.loads(row.private_features_json),
        status=ItemStatus(row.status),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class ItemReadRepository(IItemRepository):
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, item_id: int) -> ItemEntity | None:
        row = self.db.get(ItemORM, item_id)
        return _entity(row) if row else None

    def list_open_items(self, item_type: ItemType) -> list[ItemEntity]:
        query = (
            select(ItemORM)
            .where(ItemORM.item_type == item_type, ItemORM.status == ItemStatus.OPEN)
            .order_by(ItemORM.id)
        )
        return [_entity(row) for row in self.db.scalars(query)]

    def recent(self, item_type: ItemType) -> list[ItemEntity]:
        query = (
            select(ItemORM)
            .where(ItemORM.item_type == item_type)
            .order_by(ItemORM.created_at.desc(), ItemORM.id.desc())
            .limit(20)
        )
        return [_entity(row) for row in self.db.scalars(query)]

    def set_status(self, lost_id: int, found_id: int, status: ItemStatus) -> None:
        previous = {
            ItemStatus.NEGOTIATING: ItemStatus.OPEN,
            ItemStatus.OPEN: ItemStatus.NEGOTIATING,
            ItemStatus.MATCHED: ItemStatus.NEGOTIATING,
            ItemStatus.CLOSED: ItemStatus.MATCHED,
        }[status]
        # Guard both rows before changing either, even when only one was claimed.
        eligible = (
            ItemORM.id.in_((lost_id, found_id)),
            ItemORM.status == previous,
        )
        count = select(func.count()).select_from(ItemORM).where(*eligible).scalar_subquery()
        statement = (
            update(ItemORM)
            .where(*eligible, count == 2)
            .values(status=status)
            .returning(ItemORM.id)
        )
        if len(self.db.scalars(statement).all()) != 2:
            raise AppError(409, "物品状态已变更，请刷新后重试")
