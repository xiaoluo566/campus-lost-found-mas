from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Path as PathParam, Query, UploadFile
from fastapi.responses import FileResponse

from app.domain.enums import ItemCategory, ItemStatus, ItemType
from app.schemas.common import ApiResponse
from app.core.exceptions import AppError
from app.schemas.item_schema import (
    ImageUploadDTO, ItemCreateRequest, ItemDeletedDTO, ItemPageDTO, ItemPublicDTO,
    ItemUpdateRequest,
)
from .deps import Config, CurrentUser, Items

router = APIRouter(prefix="/items", tags=["items"])
Key = Annotated[int, PathParam(gt=0, le=2**63 - 1)]


@router.get("/images/{filename}", include_in_schema=False)
def serve_image(filename: str, settings: Config) -> FileResponse:
    if Path(filename).name != filename:
        raise AppError(404, "图片不存在")
    target = settings.upload_dir / filename
    if not target.is_file():
        raise AppError(404, "图片不存在")
    return FileResponse(target)


@router.get("")
def list_items(
    service: Items,
    item_type: ItemType | None = None,
    category: ItemCategory | None = None,
    campus_zone: Annotated[str | None, Query(max_length=64)] = None,
    status: ItemStatus | None = None,
    keyword: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApiResponse[ItemPageDTO]:
    result = service.list_items(
        item_type=item_type.value if item_type else None,
        category=category.value if category else None,
        campus_zone=campus_zone,
        status=status.value if status else None,
        keyword=keyword,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(data=ItemPageDTO.model_validate(result))


@router.post("", status_code=201)
def create_item(request: ItemCreateRequest, user: CurrentUser,
                service: Items) -> ApiResponse[ItemPublicDTO]:
    return ApiResponse(data=service.create_item(user, request))


@router.get("/{item_id}")
def get_item(item_id: Key, service: Items) -> ApiResponse[ItemPublicDTO]:
    return ApiResponse(data=service.get_item(item_id))


@router.patch("/{item_id}")
def update_item(item_id: Key, request: ItemUpdateRequest, user: CurrentUser,
                service: Items) -> ApiResponse[ItemPublicDTO]:
    return ApiResponse(data=service.update_item(user, item_id, request))


@router.delete("/{item_id}")
def delete_item(item_id: Key, user: CurrentUser,
                service: Items) -> ApiResponse[ItemDeletedDTO]:
    return ApiResponse(data=ItemDeletedDTO.model_validate(service.delete_item(user, item_id)))


@router.post("/{item_id}/image")
async def upload_image(item_id: Key, user: CurrentUser, service: Items,
                       file: Annotated[UploadFile, File()]) -> ApiResponse[ImageUploadDTO]:
    return ApiResponse(data=ImageUploadDTO.model_validate(
        await service.upload_image(user, item_id, file)
    ))


