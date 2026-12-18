from fastapi import APIRouter

from app.services.item_service import ItemService

router = APIRouter(prefix="/items", tags=["items"])

# TODO(Member B) 接入正式请求校验、权限控制和响应模型。


@router.get("", status_code=501)
def list_items() -> None:
    ItemService.unavailable()


@router.post("", status_code=501)
def create_item() -> None:
    ItemService.unavailable()


@router.get("/{item_id}", status_code=501)
def get_item(item_id: str) -> None:
    ItemService.unavailable()


@router.patch("/{item_id}", status_code=501)
def update_item(item_id: str) -> None:
    ItemService.unavailable()


@router.delete("/{item_id}", status_code=501)
def delete_item(item_id: str) -> None:
    ItemService.unavailable()


@router.post("/{item_id}/image", status_code=501)
def upload_image(item_id: str) -> None:
    ItemService.unavailable()
