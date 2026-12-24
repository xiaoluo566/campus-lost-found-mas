from pathlib import Path
from secrets import token_hex

from fastapi import UploadFile

from app.core.exceptions import AppError

_FORMATS = {
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    ".webp": ("image/webp", b"RIFF"),
}


class UploadHelper:
    def __init__(self, directory: Path, max_bytes: int) -> None:
        self.directory = directory
        self.max_bytes = max_bytes

    async def save_image(self, upload: UploadFile) -> tuple[str, Path]:
        extension = Path(upload.filename or "").suffix.lower()
        media_type = _FORMATS.get(extension)
        if media_type is None:
            raise AppError(400, "仅支持 JPG、PNG、WebP 图片")
        content = await upload.read(self.max_bytes + 1)
        if not content or len(content) > self.max_bytes:
            raise AppError(400, "图片为空或超过大小限制")
        if not content.startswith(media_type[1]):
            raise AppError(400, "图片内容与文件扩展名不匹配")
        if extension == ".webp" and content[8:12] != b"WEBP":
            raise AppError(400, "图片内容与文件扩展名不匹配")

        self.directory.mkdir(parents=True, exist_ok=True)
        filename = f"{token_hex(16)}{extension}"
        target = self.directory / filename
        target.write_bytes(content)
        return f"/api/v1/items/images/{filename}", target
