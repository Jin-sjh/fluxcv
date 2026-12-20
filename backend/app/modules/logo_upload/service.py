"""
公司 Logo 上传与读取（变更 resume-school-tags-company-logos）。

- 只接受 PNG / JPEG / WebP / GIF 光栅图片，按文件魔数判断类型，不信任客户端的
  Content-Type；不接受 SVG（可携带脚本）。
- 文件保存到 DATA_DIR/uploads/logos/<uuid>.<ext>，文件名随机且不可枚举。
"""

import re
import uuid
from pathlib import Path
from typing import Optional

from app.config import settings
from app.exceptions import LogoUploadException

LOGO_DIR_PARTS = ("uploads", "logos")
MAX_LOGO_BYTES = 2 * 1024 * 1024

_MEDIA_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
}
_FILENAME_RE = re.compile(r"^[0-9a-f]{32}\.(png|jpg|webp|gif)$")


def logo_dir() -> Path:
    return settings.DATA_DIR.joinpath(*LOGO_DIR_PARTS)


def detect_extension(data: bytes) -> Optional[str]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def save_logo(data: bytes) -> str:
    """校验图片内容并落盘，返回随机文件名；失败时不写文件。"""
    if not data:
        raise LogoUploadException(
            message="请选择图片文件",
            code="INVALID_IMAGE",
            status_code=422,
        )
    if len(data) > MAX_LOGO_BYTES:
        raise LogoUploadException(
            message="图片不能超过 2MB",
            code="LOGO_TOO_LARGE",
            status_code=413,
            details={"max_bytes": MAX_LOGO_BYTES},
        )
    extension = detect_extension(data)
    if extension is None:
        raise LogoUploadException(
            message="只支持 PNG、JPEG、WebP、GIF 图片",
            code="INVALID_IMAGE",
            status_code=422,
        )
    directory = logo_dir()
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{extension}"
    (directory / filename).write_bytes(data)
    return filename


def logo_path(filename: str) -> Optional[Path]:
    """按合法文件名取出已存在的文件路径；不合法或不存在返回 None。"""
    if not _FILENAME_RE.fullmatch(filename):
        return None
    path = logo_dir() / filename
    return path if path.is_file() else None


def media_type_for(filename: str) -> str:
    extension = filename.rsplit(".", 1)[-1]
    return _MEDIA_TYPES.get(extension, "application/octet-stream")
