import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.domain.entities import UserEntity
from app.domain.enums import ItemStatus
from app.infrastructure.orm_models import ItemORM
from app.infrastructure.repositories.item_read_repo import ItemReadRepository
from app.infrastructure.repositories.item_write_repo import ItemWriteRepository
from app.schemas.item_schema import ItemCreateRequest, ItemPublicDTO, ItemUpdateRequest
from app.services.upload_helper import UploadHelper


def _public(item: ItemORM) -> ItemPublicDTO:
    return ItemPublicDTO(
        id=item.id,
        owner_id=item.owner_id,
        item_type=item.item_type,
        title=item.title,
        category=item.category,
        color=item.color,
        brand=item.brand,
        campus_zone=item.campus_zone,
        event_time=item.event_time,
        estimated_value=item.estimated_value,
        public_summary=item.public_summary,
        tags=json.loads(item.tags_json),
        image_url=item.image_url,
        finder_preferences=json.loads(item.finder_preferences_json),
        status=item.status,
        private_feature_count=int(bool(json.loads(item.private_features_json))),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


class ItemService:
    def __init__(self, db: Session, upload_dir: Path, max_upload_bytes: int) -> None:
        self.db = db
        self.read_repo = ItemReadRepository(db)
        self.write_repo = ItemWriteRepository(db)
        self.uploads = UploadHelper(upload_dir, max_upload_bytes)

    @contextmanager
    def _write(self) -> Iterator[None]:
        try:
            self.db.execute(text("BEGIN IMMEDIATE"))
            yield
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def list_items(self, *, item_type: str | None, category: str | None,
                   campus_zone: str | None, status: str | None, keyword: str | None,
                   page: int, page_size: int) -> dict:
        query = select(ItemORM)
        if item_type:
            query = query.where(ItemORM.item_type == item_type)
        if category:
            query = query.where(ItemORM.category == category)
        if campus_zone:
            query = query.where(ItemORM.campus_zone == campus_zone)
        if status:
            query = query.where(ItemORM.status == status)
        if keyword:
            pattern = f"%{keyword.strip()}%"
            query = query.where(
                ItemORM.title.ilike(pattern) | ItemORM.public_summary.ilike(pattern)
            )
        total = self.db.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = self.db.scalars(
            query.order_by(ItemORM.created_at.desc(), ItemORM.id.desc())
            .offset((page - 1) * page_size).limit(page_size)
        )
        return {"items": [_public(item) for item in rows], "total": total,
                "page": page, "page_size": page_size}

    def get_item(self, item_id: int) -> ItemPublicDTO:
        item = self.db.get(ItemORM, item_id)
        if item is None:
            raise AppError(404, "物品不存在")
        return _public(item)

    def create_item(self, user: UserEntity, request: ItemCreateRequest) -> ItemPublicDTO:
        with self._write():
            values = request.model_dump()
            if values["finder_preferences"] is not None:
                values["finder_preferences"] = values["finder_preferences"]
            else:
                values["finder_preferences"] = {}
            item = self.write_repo.create(user.id, values)
            result = _public(item)
        return result

    def update_item(self, user: UserEntity, item_id: int,
                    request: ItemUpdateRequest) -> ItemPublicDTO:
        with self._write():
            item = self.db.get(ItemORM, item_id)
            if item is None:
                raise AppError(404, "物品不存在")
            if item.owner_id != user.id:
                raise AppError(403, "仅发布者本人可编辑物品")
            if item.status != ItemStatus.OPEN:
                raise AppError(409, "仅开放状态物品可编辑")
            values = request.model_dump(exclude_unset=True)
            if "finder_preferences" in values:
                values["finder_preferences"] = values["finder_preferences"] or {}
            result = _public(self.write_repo.update_open(item_id, values))
        return result

    def delete_item(self, user: UserEntity, item_id: int) -> dict:
        with self._write():
            item = self.db.get(ItemORM, item_id)
            if item is None:
                raise AppError(404, "物品不存在")
            if item.owner_id != user.id:
                raise AppError(403, "仅发布者本人可关闭物品")
            self.write_repo.close_open(item_id)
        return {"deleted_item_id": item_id, "status": "closed"}

    async def upload_image(self, user: UserEntity, item_id: int, upload) -> dict:
        item = self.db.get(ItemORM, item_id)
        if item is None:
            raise AppError(404, "物品不存在")
        if item.owner_id != user.id:
            raise AppError(403, "仅发布者本人可上传图片")
        image_url, path = await self.uploads.save_image(upload)
        try:
            with self._write():
                previous = self.write_repo.set_image(item_id, image_url)
            if previous:
                self._remove_upload(previous)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {"item_id": item_id, "image_url": image_url}

    def _remove_upload(self, image_url: str) -> None:
        filename = image_url.rsplit("/", 1)[-1]
        if filename and Path(filename).name == filename:
            (self.uploads.directory / filename).unlink(missing_ok=True)
